#!/bin/sh
# Set up the render engine this skill drives. Thin wrapper around the repository's own installer so the
# skill and the app share one toolchain; it prints LIB=<path> last, like the app expects.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../../.." && pwd)          # plugin/skills/vgoh-film/scripts -> repo root
LIB="$ROOT/render-engine"
[ -d "$LIB" ] || { echo "render-engine/ not found under $ROOT" >&2; exit 1; }
sh "$LIB/setup.sh" "$@"
echo "LIB=$LIB"
