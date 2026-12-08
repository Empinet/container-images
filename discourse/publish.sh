#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

image=ghcr.io/empinet/discourse
version="$(cat discourse/VERSION)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+-[0-9]+$ ]] || { echo 'Invalid release version' >&2; exit 1; }
candidate="$image:build-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
release="$image:$version"
temporary="$(mktemp -d)"
trap 'rm -rf "$temporary"' EXIT
refs=()
for arch in amd64 arm64; do
    ref="$candidate-$arch"
    docker load --input "discourse-$arch/image.tar.gz"
    docker push "$ref"
    refs+=("$ref")
    docker image rm "$ref" > /dev/null
done
# A candidate establishes registry read/write access before checking release-tag absence.
docker buildx imagetools create --tag "$candidate" "${refs[@]}"
docker buildx imagetools inspect "$candidate" --raw | python3 -c 'import json,sys; m=json.load(sys.stdin); assert {p["platform"]["architecture"] for p in m["manifests"] if p["platform"]["os"] == "linux"} == {"amd64", "arm64"}'
docker buildx imagetools inspect "$candidate" --format '{{json .Image}}' > "$temporary/candidate.json"
if docker buildx imagetools inspect "$release" --format '{{json .Image}}' > "$temporary/release.json" 2> "$temporary/error"; then
    python3 - "$temporary" <<'PY'
import json
from pathlib import Path
import sys
root = Path(sys.argv[1])
candidate = json.loads((root / 'candidate.json').read_text())
release = json.loads((root / 'release.json').read_text())
for arch in ('amd64', 'arm64'):
    key = 'linux/' + arch
    expected = candidate[key]['config']['Labels']['io.empinet.discourse-source']
    actual = (release.get(key, {}).get('config', {}).get('Labels') or {}).get('io.empinet.discourse-source')
    if not expected or expected != actual:
        raise SystemExit('Release tag already exists with different sources; bump discourse/VERSION.')
print('Unchanged image source is already published for both architectures.')
PY
    exit 0
elif ! grep -q 'manifest unknown' "$temporary/error" &&
     ! grep -Fxq "ERROR: $release: not found" "$temporary/error"; then
    cat "$temporary/error" >&2
    exit 1
fi
docker buildx imagetools create --tag "$release" "$candidate"
docker buildx imagetools inspect "$release" --raw | python3 -c 'import json,sys; m=json.load(sys.stdin); assert {p["platform"]["architecture"] for p in m["manifests"] if p["platform"]["os"] == "linux"} == {"amd64", "arm64"}'
