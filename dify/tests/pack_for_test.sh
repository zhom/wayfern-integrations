#!/bin/sh
# Packs the plugin with the address of the stand-in API in place of the real one.
# Usage: pack_for_test.sh DIFY_CLI API_ORIGIN OUTPUT
set -eu
cli=$(realpath "$1") origin=$2 output=$3
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R "$(dirname "$0")/.." "$work/wayfern"
rm -rf "$work/wayfern/build"
sed -i.bak "s|^API_URL = .*|API_URL = \"$origin/api/v1\"|" "$work/wayfern/wayfern_api/client.py"
rm "$work/wayfern/wayfern_api/client.py.bak"
"$cli" plugin package "$work/wayfern" -o "$output"
