"""
Debate Orchestrator for Multi-Expert Analysis.

Coordinates parallel expert analysis, debate rounds, and adjudication.
"""

import json
import math
import time
import logging
import atexit
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, ClassVar

from ..client import BackendClient
from ..models import (
    Finding,
    ExpertResult,
    ConsensusResult,
    Verdict,
    TaskConfig,
    Tier,
)
from ..config import (
    CONSENSUS_THRESHOLD_FAST,
    CONSENSUS_THRESHOLD_STANDARD,
)
from ..constants import WorkerConstants, QualityThresholds, _cli_for_model

logger = logging.getLogger(__name__)

FINDINGS_FORMAT = """- findings: array of objects with severity (critical, high, medium, low), issue, recommendation, location"""

VERDICT_FORMAT = f"""{FINDINGS_FORMAT}
- recommendations: array of strings
- action_items: array of strings"""


def parse_verdict_fields(output: Any, expert_results: List[ExpertResult]) -> Dict[str, Any]:
    """
    Read Verdict list fields from adjudicator JSON.

    Falls back to the experts' own findings when the adjudicator returns none,
    so a malformed answer never looks like clean code.
    """
    data = output if isinstance(output, dict) else {}

    def items(key: str) -> list:
        value = data.get(key)
        return value if isinstance(value, list) else []

    def texts(key: str) -> List[str]:
        return [i if isinstance(i, str) else json.dumps(i) for i in items(key)]

    findings = [Finding.from_dict(f) for f in items("findings") if isinstance(f, dict)]
    findings = [f for f in findings if f.issue]
    return {
        "findings": findings or ConsensusCalculator.calculate(expert_results).all_findings,
        "recommendations": texts("recommendations"),
        "action_items": texts("action_items"),
    }


def require_expert_success(results: List[ExpertResult]) -> None:
    """Raise when no expert answered: an empty verdict would read as clean code."""
    if not any(not r.error for r in results):
        errors = "; ".join(f"{r.expert_name}: {r.error}" for r in results)
        raise RuntimeError(f"No expert completed the analysis ({errors or 'none ran'})")


def build_findings(
    results: List[ExpertResult],
    exclude: Optional[str] = None,
) -> str:
    """
    Build findings string from expert results.

    Args:
        results: List of expert results
        exclude: Optional expert name to exclude

    Returns:
        Formatted findings string
    """
    parts = []
    for result in results:
        if result.error:
            continue
        if exclude and result.expert_name == exclude:
            continue
        parts.append(f"### {result.expert_name} Expert:\n{result.raw_output}\n")
    return "\n".join(parts)


def _resolve_client(
    base_client: "BackendClient",
    task_config: "TaskConfig",
    expert_name: str,
) -> "BackendClient":
    """
    Return the appropriate client for an expert.

    If task_config.expert_models has a model override for this expert AND it
    differs from the base client's model, create and return a new BackendClient
    with the override model. Otherwise return base_client unchanged.
    """
    model = task_config.expert_models.get(expert_name)
    if not model or model == getattr(base_client, "model", None):
        return base_client
    return BackendClient(
        model=model,
        fallback_model=getattr(base_client, "fallback_model", "sonnet"),
        verbose=getattr(base_client, "verbose", False),
        cli_type=_cli_for_model(model),
    )


class ConsensusCalculator:
    """Calculate consensus between expert findings."""

    @staticmethod
    def calculate(expert_results: List[ExpertResult]) -> ConsensusResult:
        """
        Calculate consensus between expert findings.

        Args:
            expert_results: List of expert analysis results

        Returns:
            ConsensusResult with score and categorized findings
        """
        if not expert_results:
            return ConsensusResult(score=0.0)

        # Extract all findings
        all_findings: List[Finding] = []
        for result in expert_results:
            all_findings.extend(result.findings)

        if not all_findings:
            return ConsensusResult(score=1.0)

        # Count findings by normalized key, tracking which expert raised each
        finding_counts: Dict[tuple, int] = {}
        finding_by_key: Dict[tuple, List[Finding]] = {}
        finding_key_to_expert: Dict[tuple, str] = {}  # key → first expert who raised it

        for result in expert_results:
            for finding in result.findings:
                key = (finding.severity, finding.issue)
                finding_counts[key] = finding_counts.get(key, 0) + 1
                if key not in finding_by_key:
                    finding_by_key[key] = []
                    finding_key_to_expert[key] = result.expert_name
                finding_by_key[key].append(finding)

        # Calculate consensus threshold (80% of experts, ceiling to avoid false consensus)
        threshold = math.ceil(len(expert_results) * QualityThresholds.CONSENSUS_PERCENTAGE / 100)

        # Categorize findings
        consensus_findings: List[Finding] = []
        disputed_findings: List[Finding] = []
        unique_findings: Dict[str, List[Finding]] = {}

        for key, count in finding_counts.items():
            if count >= threshold:
                # Consensus finding
                consensus_findings.append(finding_by_key[key][0])
            elif count > 1:
                # Disputed finding
                disputed_findings.append(finding_by_key[key][0])
            else:
                # Unique finding — keyed by expert_name from ExpertResult
                expert_name = finding_key_to_expert.get(key, "unknown")
                if expert_name not in unique_findings:
                    unique_findings[expert_name] = []
                unique_findings[expert_name].append(finding_by_key[key][0])

        # Calculate consensus score
        total_unique = len(finding_counts)
        consensus_count = sum(1 for c in finding_counts.values() if c >= threshold)

        score = consensus_count / total_unique if total_unique > 0 else 1.0

        # Build disagreement summary (keyed by expert_name)
        disagreement_parts = []
        for expert_name, findings in unique_findings.items():
            issues = [f.issue for f in findings[:3]]
            if issues:
                disagreement_parts.append(
                    f"{expert_name} uniquely raised: {', '.join(issues)}"
                )
        disagreement_summary = "; ".join(disagreement_parts)

        return ConsensusResult(
            score=score,
            consensus_findings=consensus_findings,
            disputed_findings=disputed_findings,
            unique_findings=unique_findings,
            disagreement_summary=disagreement_summary,
        )


class ForcedFindingValidator:
    """Ensure that zero expert findings triggers deeper analysis."""

    @staticmethod
    def should_force_deep(expert_results: List[ExpertResult]) -> bool:
        """
        Return True if all non-errored experts returned zero findings.

        When all experts return nothing, we assume shallow analysis rather than
        a perfectly clean codebase. Force DEEP tier to re-examine.
        """
        successful = [r for r in expert_results if not r.error]
        if not successful:
            return False  # All errored — can't judge
        total_findings = sum(len(r.findings) for r in successful)
        return total_findings == 0


class ExpertRunner:
    """Runs expert analysis in parallel using pooled threads."""

    # Shared thread pool for all instances
    _executor: ClassVar[ThreadPoolExecutor] = ThreadPoolExecutor(max_workers=WorkerConstants.ORCHESTRATOR_MAX_WORKERS)

    def __init__(self, client: BackendClient, task_config: TaskConfig, verbose: bool = False,
                 context_prefix: str = ""):
        self.client = client
        self.task_config = task_config
        self.verbose = verbose
        self.context_prefix = context_prefix

    def run_parallel(self, content: str) -> List[ExpertResult]:
        """
        Run all experts in parallel using pooled threads.

        Args:
            content: Content to analyze

        Returns:
            List of expert results
        """
        import concurrent.futures

        results: List[ExpertResult] = []

        futures = {
            self._executor.submit(
                self._run_single_expert,
                expert_name,
                expert_prompt,
                content,
            ): expert_name
            for expert_name, expert_prompt in self.task_config.experts.items()
        }

        for future in concurrent.futures.as_completed(futures):
            expert_name = futures[future]
            try:
                result = future.result()
                results.append(result)
                if self.verbose:
                    logger.info(f"[{expert_name} Expert] completed")
            except Exception as e:
                logger.error(f"[{expert_name} Expert] failed: {e}")
                results.append(ExpertResult(
                    expert_name=expert_name,
                    expert_type=self.task_config.task_type,
                    error=str(e),
                ))

        return results

    def _run_single_expert(
        self,
        expert_name: str,
        expert_prompt: str,
        content: str,
    ) -> ExpertResult:
        """Run a single expert analysis with persona identity."""
        from ..config import EXPERT_PERSONAS

        persona = EXPERT_PERSONAS.get(expert_name.upper(), {})
        persona_name = None
        persona_intro = ""
        if persona:
            persona_name = f"{persona['name']} ({persona['title']})"
            persona_intro = (
                f"You are {persona['name']}, {persona['title']}.\n"
                f"Your style: {persona['style']}\n\n"
            )

        prompt = f"""{persona_intro}{self.context_prefix}{expert_prompt}

Content to analyze:
```
{content}
```

Output your findings as structured JSON with:
{FINDINGS_FORMAT}"""

        start_time = time.time()

        try:
            client = _resolve_client(self.client, self.task_config, expert_name)
            output = client.run_json(prompt)
            duration_ms = (time.time() - start_time) * 1000

            # Parse findings from JSON
            findings = []
            raw_findings = output.get("findings", [])
            if isinstance(raw_findings, list):
                for f in raw_findings:
                    if isinstance(f, dict):
                        findings.append(Finding.from_dict(f))

            return ExpertResult(
                expert_name=expert_name,
                expert_type=self.task_config.task_type,
                findings=findings,
                raw_output=json.dumps(output),
                duration_ms=duration_ms,
                persona_name=persona_name,
            )

        except Exception as e:
            return ExpertResult(
                expert_name=expert_name,
                expert_type=self.task_config.task_type,
                error=str(e),
                persona_name=persona_name,
            )

    @classmethod
    def shutdown(cls) -> None:
        """
        Shutdown the shared thread pool.

        Call this when done with all ExpertRunner instances to free resources.
        """
        cls._executor.shutdown(wait=True)

    @classmethod
    def get_executor(cls) -> ThreadPoolExecutor:
        """Get the shared thread pool for external use (e.g. DebatePhase)."""
        return cls._executor

    @classmethod
    def _register_cleanup(cls) -> None:
        """Register atexit handler for automatic cleanup."""
        atexit.register(cls.shutdown)


# Register cleanup on module import
ExpertRunner._register_cleanup()


class Adjudicator:
    """Synthesizes final verdict from expert debates."""

    def __init__(self, client: BackendClient, task_config: TaskConfig, verbose: bool = False):
        self.client = client
        self.task_config = task_config
        self.verbose = verbose

    def adjudicate(self, debate_results: List[ExpertResult]) -> Verdict:
        """
        Run adjudication phase.

        Args:
            debate_results: Results from debate phase

        Returns:
            Final verdict
        """
        all_findings = build_findings(debate_results)

        prompt = f"""You are a {self.task_config.task_type} Adjudicator.

{self.task_config.adjudicator_role}

Expert Debates:
{all_findings}

Output your ADJUDICATION as structured JSON with:
{VERDICT_FORMAT}
{self.task_config.output_format}"""

        output = self.client.run_json(prompt)

        return Verdict(
            task_type=self.task_config.task_type,
            consensus_score=0.0,  # Will be set by caller
            tier_used=Tier.STANDARD.value,
            raw_output=json.dumps(output),
            **parse_verdict_fields(output, debate_results),
        )

    def run_judge_evaluation(
        self,
        verdict1: Verdict,
        debate_results: List[ExpertResult],
    ) -> Verdict:
        """
        Run judge evaluation for DEEP tier.

        Args:
            verdict1: First verdict
            debate_results: Results from debate phase

        Returns:
            Final verdict with judge confidence
        """
        # Generate second adjudication with different focus
        all_findings = build_findings(debate_results)

        prompt2 = f"""You are a {self.task_config.task_type} Adjudicator with a focus on practical impact.

Expert Debates:
{all_findings}

Focus on real-world impact and provide actionable recommendations.

Output your ADJUDICATION as structured JSON with:
{VERDICT_FORMAT}
{self.task_config.output_format}"""

        output2 = self.client.run_json(prompt2)

        # Run judge to select best
        judge_prompt = f"""You are a neutral Judge evaluating multiple verdicts.

Evaluate each verdict on these criteria (score 0-100 each):

1. COMPLETENESS: All expert findings addressed (0-25)
2. CONSENSUS_ACCURACY: Consensus points correctly identified (0-25)
3. CONFLICT_RESOLUTION: Conflicts resolved with reasoning (0-25)
4. ACTIONABILITY: Clear, prioritized action items (0-25)

### Verdict 1:
{verdict1.raw_output}

### Verdict 2:
{json.dumps(output2)}

Output your evaluation as JSON:
{{
  "verdict_scores": [{{"verdict": 1, "total": 85, "dimensions": {{"completeness": 22, "consensus_accuracy": 21, "conflict_resolution": 20, "actionability": 22}}}}, ...],
  "selected_verdict": 1,
  "confidence": 90,
  "reasoning": "Brief explanation of selection"
}}"""

        judgment = self.client.run_json(judge_prompt)

        selected = judgment.get("selected_verdict", 1)
        confidence = judgment.get("confidence", 50)
        reasoning = judgment.get("reasoning", "")

        final_verdict = verdict1 if selected == 1 else Verdict(
            task_type=self.task_config.task_type,
            consensus_score=0.0,
            tier_used=Tier.DEEP.value,
            raw_output=json.dumps(output2),
            **parse_verdict_fields(output2, debate_results),
        )

        final_verdict.judge_confidence = confidence
        final_verdict.judge_reasoning = reasoning

        return final_verdict


class DebatePhase:
    """Runs debate rounds between experts."""

    def __init__(self, client: BackendClient, task_config: TaskConfig, verbose: bool = False):
        self.client = client
        self.task_config = task_config
        self.verbose = verbose

    def _select_peers(self, expert_idx: int, total: int, k: int) -> List[int]:
        """
        Select k peer indices for an expert using deterministic round-robin.

        Each expert sees the k experts that follow it in the list (wrapping around).

        Args:
            expert_idx: Index of the current expert (0 to total-1)
            total: Total number of experts
            k: Desired number of peers to see

        Returns:
            Sorted list of peer indices (length min(k, total-1))
        """
        actual_k = min(k, total - 1)
        return sorted((expert_idx + i + 1) % total for i in range(actual_k))

    def run(self, expert_results: List[ExpertResult]) -> List[ExpertResult]:
        """
        Run debate phase between experts in parallel.

        Args:
            expert_results: Results from initial expert analysis

        Returns:
            Updated results after debate
        """
        import concurrent.futures

        valid_results = [r for r in expert_results if not r.error]
        if not valid_results:
            return []

        # Build shared findings string for full topology (O(n) total).
        all_findings_str = build_findings(expert_results)

        # Sparse topology: pre-compute per-expert peer findings when k is set.
        k = self.task_config.sparse_topology_k
        if k is not None:
            peer_findings: Dict[str, str] = {
                r.expert_name: build_findings(
                    [valid_results[i] for i in self._select_peers(idx, len(valid_results), k)]
                )
                for idx, r in enumerate(valid_results)
            }
        else:
            peer_findings = {r.expert_name: all_findings_str for r in valid_results}

        def _debate_one(result: ExpertResult) -> ExpertResult:
            findings_str = peer_findings[result.expert_name]
            prompt = f"""You are the {result.expert_name} Expert.

Your initial findings:
{result.raw_output}

Other experts' findings:
{findings_str}

Instructions:
1. Compare your findings with other experts
2. Identify duplicate or related issues
3. Validate ratings
4. Propose consolidated findings

Output your revised analysis as JSON."""

            try:
                client = _resolve_client(self.client, self.task_config, result.expert_name)
                output = client.run_json(prompt)

                # Parse new findings from debate output (not reusing old ones)
                new_findings = []
                raw_findings = output.get("findings", [])
                if isinstance(raw_findings, list):
                    for f in raw_findings:
                        if isinstance(f, dict):
                            new_findings.append(Finding.from_dict(f))

                # Fall back to original findings if debate produced none
                final_findings = new_findings if new_findings else result.findings

                return ExpertResult(
                    expert_name=result.expert_name,
                    expert_type=result.expert_type,
                    findings=final_findings,
                    raw_output=json.dumps(output),
                )
            except Exception as e:
                logger.error(f"Debate failed for {result.expert_name}: {e}")
                return result

        debate_results: List[ExpertResult] = []
        futures = {
            ExpertRunner.get_executor().submit(_debate_one, result): result.expert_name
            for result in valid_results
        }

        for future in concurrent.futures.as_completed(futures):
            expert_name = futures[future]
            try:
                debate_results.append(future.result())
                if self.verbose:
                    logger.info(f"[{expert_name} Debate] completed")
            except Exception as e:
                logger.error(f"Debate future failed for {expert_name}: {e}")
                for r in valid_results:
                    if r.expert_name == expert_name:
                        debate_results.append(r)
                        break

        return debate_results


class DebateOrchestrator:
    """
    Coordinates multi-expert debate with adjudication.

    This is a thin orchestrator that delegates to specialized components:
    - ExpertRunner: Parallel expert execution
    - ConsensusCalculator: Consensus calculation
    - DebatePhase: Expert debate rounds
    - Adjudicator: Final verdict synthesis

    Flow:
    1. Run experts in parallel (ExpertRunner)
    2. Calculate consensus (ConsensusCalculator)
    3. Select tier based on consensus
    4. Run debate if needed (DebatePhase)
    5. Run adjudication (Adjudicator)
    6. Run judge if DEEP tier (Adjudicator)
    """

    def __init__(
        self,
        client: BackendClient,
        task_config: TaskConfig,
        verbose: bool = False,
    ):
        """
        Initialize orchestrator.

        Args:
            client: BackendClient instance
            task_config: Task configuration
            verbose: Enable verbose logging
        """
        self.client = client
        self.task_config = task_config
        self.verbose = verbose

        # Load project constitution if available
        from ..context_loader import ContextLoader
        context_prefix = ContextLoader().format_for_prompt()

        # Initialize components
        self.expert_runner = ExpertRunner(client, task_config, verbose, context_prefix=context_prefix)
        self.adjudicator = Adjudicator(client, task_config, verbose)
        self.debate_phase = DebatePhase(client, task_config, verbose)

    def analyze(self, content: str, tier: str = Tier.AUTO.value, elicit: Optional[str] = None) -> Verdict:
        """
        Run complete multi-expert analysis.

        Args:
            content: Content to analyze
            tier: Quality tier (auto, fast, standard, deep)

        Returns:
            Final adjudicated verdict
        """
        try:
            # Phase 1: Run experts in parallel
            expert_results = self.expert_runner.run_parallel(content)
            require_expert_success(expert_results)

            # Phase 1.5: Apply elicitation lens if requested (deepens findings before consensus)
            if elicit:
                from ..elicitation import ElicitationEngine, ElicitationMethod
                engine = ElicitationEngine(client=self.client)
                methods = ElicitationMethod.ALL if elicit == "all" else [elicit]
                for method in methods:
                    expert_results = engine.apply(method, expert_results, content)

            # Phase 2: Calculate consensus and pick the tier
            consensus = ConsensusCalculator.calculate(expert_results)
            if tier == Tier.AUTO.value and ForcedFindingValidator.should_force_deep(expert_results):
                logger.warning("All experts returned 0 findings — forcing DEEP tier for deeper analysis")
                selected_tier = Tier.DEEP.value
            else:
                selected_tier = self._select_tier(tier, consensus)

            if self.verbose:
                logger.info(f"Consensus: {consensus.percentage:.0f}% → Tier: {selected_tier}")

            # FAST tier: Return expert findings directly
            if selected_tier == Tier.FAST.value:
                return self._create_verdict_from_consensus(
                    consensus, selected_tier
                )

            # Phase 3: Run debate
            debate_results = self.debate_phase.run(expert_results)

            # Phase 4: Run adjudication
            verdict = self.adjudicator.adjudicate(debate_results)

            # Update tier_used to reflect selected tier
            verdict.tier_used = selected_tier

            # DEEP tier: Run judge evaluation
            if selected_tier == Tier.DEEP.value:
                verdict = self.adjudicator.run_judge_evaluation(verdict, debate_results)

            verdict.consensus_score = consensus.score
            return verdict

        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            raise

    def _select_tier(
        self,
        requested_tier: str,
        consensus: ConsensusResult,
    ) -> str:
        """Select tier based on consensus and task type."""
        # If tier is explicitly set, use it
        if requested_tier != Tier.AUTO.value:
            return requested_tier

        # Critical tasks always use DEEP
        if self.task_config.always_deep:
            return Tier.DEEP.value

        # Use consensus-based selection (score is 0-1, percentage is 0-100)
        consensus_pct = consensus.percentage
        tier_thresholds = [
            (CONSENSUS_THRESHOLD_FAST, Tier.FAST.value),
            (CONSENSUS_THRESHOLD_STANDARD, Tier.STANDARD.value),
        ]
        for threshold, tier in tier_thresholds:
            if consensus_pct >= threshold:
                return tier
        return Tier.DEEP.value

    def _create_verdict_from_consensus(
        self,
        consensus: ConsensusResult,
        tier: str,
    ) -> Verdict:
        """Create verdict directly from consensus for FAST tier."""
        return Verdict(
            task_type=self.task_config.task_type,
            consensus_score=consensus.score,
            tier_used=tier,
            findings=consensus.all_findings,
        )