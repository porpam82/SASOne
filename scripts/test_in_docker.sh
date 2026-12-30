#!/usr/bin/env bash
set -euo pipefail
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
IMAGE=${SASONE_TEST_IMAGE:-sasone-ci-test:local}
MODE=full
ARGS=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --focused) MODE=focused ;;
    --full) MODE=full ;;
    --spec) MODE=spec ;;
    --openxml) MODE=openxml ;;
    --) shift; ARGS+=("$@") ; break ;;
    *) ARGS+=("$1") ;;
  esac
  shift
done
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  docker build --pull=false --file "$ROOT/Dockerfile.test" --tag "$IMAGE" "$ROOT"
fi
case "$MODE" in
  focused) CMD='python -m pytest -q -m "not e2e"' ;;
  full) CMD='python -m pytest -q -m "not e2e" --disable-warnings' ;;
  spec) CMD='python scripts/specification_regression.py --output /tmp/specification-regression' ;;
  openxml) CMD='python scripts/openxml_regression.py --output /tmp/openxml-regression --validator scripts/openxml/bin/Release/net8.0/Validator.dll --dotnet /usr/bin/dotnet' ;;
esac
if [ "${#ARGS[@]}" -gt 0 ]; then
  CMD="python -m pytest -q ${ARGS[*]}"
fi
exec docker run --rm --network=none --user "$(id -u):$(id -g)" \
  -e PYTHONPATH=/workspace -e HOME=/tmp -e VIYADOCSAS_PAGINATION_PYTHON=/usr/bin/python3 \
  -e DOTNET_CLI_HOME=/tmp/dotnet -e NUGET_PACKAGES=/tmp/nuget \
  -w /workspace -v "$ROOT:/workspace:ro" "$IMAGE" sh -eu -c "$CMD"
