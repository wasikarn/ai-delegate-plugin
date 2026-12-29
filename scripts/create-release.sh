#!/bin/bash
# create-release.sh - Tag a release with its CHANGELOG notes and push the tag
# Usage: ./scripts/create-release.sh <version>

set -euo pipefail

# Check if version is provided
if [ $# -eq 0 ]; then
    echo "Usage: $0 <version>"
    echo "Example: $0 0.0.1"
    exit 1
fi

VERSION=$1
TAG="v${VERSION}"

# Get current branch
BRANCH=$(git rev-parse --abbrev-ref HEAD)

echo "Creating release ${TAG} from branch ${BRANCH}"
echo "---"

# Check for uncommitted changes
if [ -n "$(git status --porcelain)" ]; then
    echo "ERROR: Uncommitted changes found. Please commit first."
    git status --short
    exit 1
fi

# Release notes come from the CHANGELOG section of this version
NOTES=$(awk -v head="## [${VERSION}]" '/^## / { on = (index($0, head) == 1); next } on' CHANGELOG.md)
if [ -z "${NOTES//[[:space:]]/}" ]; then
    echo "ERROR: CHANGELOG.md has no notes under '## [${VERSION}]'. Add them first."
    exit 1
fi

# Create tag (cleanup=whitespace keeps the "###" headings)
echo "Creating tag ${TAG}..."
git tag -a "${TAG}" --cleanup=whitespace -m "Release ${TAG}" -m "${NOTES}"

# Push tag
echo "Pushing tag to origin..."
git push origin "${TAG}"

echo "---"
echo "Tag ${TAG} created and pushed."
echo ""
echo "Next steps:"
echo "1. Go to: https://github.com/wasikarn/ai-delegate-plugin/releases/new"
echo "2. Select tag: ${TAG}"
echo "3. Title: ai-delegate-plugin ${TAG}"
echo "4. Copy release notes from CHANGELOG.md (or: git tag -l --format='%(contents:body)' ${TAG})"
echo "5. Click 'Create release'"
