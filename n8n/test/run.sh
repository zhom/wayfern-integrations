#!/bin/sh
# Runs every operation in one version of n8n. Needs Docker and a build.
# Usage: [WAYFERN_API_TOKEN=wf_...] run.sh VERSION
set -eu
cd "$(dirname "$0")/.."
version=$1
folder=$(mktemp -d)
trap 'rm -rf "$folder"' EXIT
package=$folder/.n8n/nodes/node_modules/n8n-nodes-wayfern
mkdir -p "$package"
cp -r dist package.json "$package/"
echo '{"name":"installed-nodes","private":true,"dependencies":{"n8n-nodes-wayfern":"*"}}' >"$folder/.n8n/nodes/package.json"
node test/workflow.mjs "$folder/.n8n"
image=docker.n8n.io/n8nio/n8n:$version
docker pull -q "$image" >/dev/null || docker pull -q "$image" >/dev/null
# n8n 3 makes the key that encrypts credentials at the first start of its server, so that comes first.
docker run --rm --label wayfern-test=1 -u "$(id -u):$(id -g)" -e HOME=/home/node -e N8N_DIAGNOSTICS_ENABLED=false \
  -e N8N_VERSION_NOTIFICATIONS_ENABLED=false -e N8N_ENCRYPTION_KEY=test \
  -v "$folder:/home/node" --entrypoint sh "$image" -c '
    cd /home/node/.n8n
    n8n start >start.txt 2>&1 & server=$!
    for _ in $(seq 90); do wget -qO /dev/null http://127.0.0.1:5678/healthz/readiness 2>/dev/null && break; sleep 1; done
    kill $server; wait $server || true
    { n8n import:credentials --input=credential.json && n8n import:workflow --input=workflow.json; } >import.txt 2>&1 || { cat import.txt; exit 1; }
    n8n execute --id=wayfernTest --rawOutput >result.txt 2>error.txt || { tail -20 error.txt result.txt; exit 1; }'
node test/check.mjs "$folder/.n8n/result.txt"
