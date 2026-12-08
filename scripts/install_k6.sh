#!/usr/bin/env bash
# Install k6 into ./tools/k6 (repo-local).
set -euo pipefail
VERSION="${K6_VERSION:-v1.4.2}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/tools"
if [ -x "$ROOT/tools/k6" ] && "$ROOT/tools/k6" version | grep -q "${VERSION#v}"; then
  echo "k6 $VERSION already installed"; exit 0
fi
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
URL="https://github.com/grafana/k6/releases/download/${VERSION}/k6-${VERSION}-linux-amd64.tar.gz"
echo "Downloading $URL"
curl -fsSL "$URL" -o "$TMP/k6.tgz"
tar -xzf "$TMP/k6.tgz" -C "$TMP"
install -m 755 "$TMP"/k6-*/k6 "$ROOT/tools/k6"
"$ROOT/tools/k6" version
