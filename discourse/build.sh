#!/usr/bin/env bash
set -euo pipefail

# CI/local image preparation uses disposable data, never the deployed forum volume.
cd "$(dirname "$0")"
runtime="$PWD/.runtime"
image="${1:-empinet-discourse:local}"
volume="empinet-discourse-build-$(date +%s)-$$"
cleanup() { docker volume rm "$volume" > /dev/null; }
mkdir -p "$runtime"
if [[ ! -d "$runtime/discourse_docker/.git" ]]; then
    git clone https://github.com/discourse/discourse_docker.git "$runtime/discourse_docker"
fi
git -C "$runtime/discourse_docker" fetch origin e00572d3e3de9768dd609c1a35ee93cd40e7c8e5
git -C "$runtime/discourse_docker" checkout --detach e00572d3e3de9768dd609c1a35ee93cd40e7c8e5
sed "s/host: empinet-discourse-data/host: $volume/" standalone.yml > "$runtime/discourse_docker/containers/discourse-build.yml"
docker volume create "$volume" > /dev/null
trap cleanup EXIT
(
    cd "$runtime/discourse_docker"
    if [[ "$(uname -s)" == Darwin ]]; then
        ./launcher bootstrap discourse-build --skip-prereqs
    else
        ./launcher bootstrap discourse-build
    fi
)
source_id="$(python3 -c 'import hashlib; from pathlib import Path; h=hashlib.sha256(); [h.update(Path(p).read_bytes()) for p in ("build.sh", "standalone.yml", "Dockerfile", "initialize.sh")]; print(h.hexdigest())')"
docker build --label "io.empinet.discourse-source=$source_id" --tag "$image" .
