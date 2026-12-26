#!/usr/bin/env bash
# Signs the catalog and publishes it as this repository's latest release. Run by the workflow, with
# the key in SIGNING_KEY. Does nothing when the latest release already holds these entries.
set -euo pipefail
cd "$(dirname "$0")/.."

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

published=()
if [ -n "$(gh release list --limit 1)" ]; then
    gh release download --pattern catalog-v1.json --dir "$work/published"
    published=(--published "$work/published/catalog-v1.json")
fi
version=$(python3 tools/catalog.py build "$work/catalog.json" "${published[@]}")
if [ "$version" = unchanged ]; then
    echo "The published catalog already holds these entries."
    exit 0
fi

sudo apt-get install --yes --quiet minisign
(umask 077 && printf '%s\n' "$SIGNING_KEY" > "$work/key")
minisign -S -s "$work/key" -m "$work/catalog.json" -x "$work/signature" -t "ppm catalog $version"
rm "$work/key"
python3 tools/catalog.py envelope "$work/catalog.json" "$work/signature" "$work/catalog-v1.json"

# Checked as ppm does: with the public key alone, on what the file to publish holds.
jq --join-output .catalog "$work/catalog-v1.json" > "$work/received.json"
jq --join-output .signature "$work/catalog-v1.json" > "$work/received.minisig"
minisign -V -p catalog.pub -m "$work/received.json" -x "$work/received.minisig"

gh release create "catalog-$version" "$work/catalog-v1.json" --target "$GITHUB_SHA" --latest \
    --title "Catalog $(date --utc --date="@$version" '+%Y-%m-%d %H:%M')" \
    --notes "ppm downloads this by itself: there is nothing to install."
