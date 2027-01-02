#!/bin/sh
# Native SAS Viya 4 read-only collector. Structured formats use a local helper.
set -eu
umask 077
VERSION=1.0.0-preview
base=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
namespace= context= deployment= ark= setinit= output= project= interactive=yes
usage() { printf '%s\n' 'Usage: sh collect_viya4.sh [--namespace NS] [--context NAME] [--deployment-dir DIR] [--project ZIP] [--ark-dir DIR] [--setinit FILE] [--output FILE.tgz] [--non-interactive]'; }
while [ "$#" -gt 0 ]; do
  case $1 in
    --help|-h) usage; exit 0;;
    --version) echo "$VERSION"; exit 0;;
    --non-interactive) interactive=no; shift; continue;;
    --namespace|--context|--deployment-dir|--ark-dir|--project|--setinit|--output)
      [ "$#" -gt 1 ] && [ -n "$2" ] || { usage >&2; exit 2; };;
    *) usage >&2; exit 2;;
  esac
  case $1 in
    --namespace) namespace=$2;; --context) context=$2;; --deployment-dir) deployment=$2;;
    --project) project=$2;; --ark-dir) ark=$2;; --setinit) setinit=$2;; --output) output=$2;;
  esac
  shift 2
done
if [ "$interactive" = yes ] && [ -t 0 ]; then
  if [ -z "$namespace" ]; then printf 'Viya namespace: '; IFS= read -r namespace; fi
  if [ -z "$deployment" ]; then printf 'Deployment directory (optional): '; IFS= read -r deployment; fi
fi
case $namespace in ''|*[!a-z0-9-]*|-*|*-) echo 'A valid Kubernetes namespace is required.' >&2; exit 2;; esac
[ "${#namespace}" -le 63 ] || exit 2
if command -v kubectl >/dev/null 2>&1; then cli=kubectl
elif command -v oc >/dev/null 2>&1; then cli=oc
else echo 'Install kubectl or oc and configure read-only access.' >&2; exit 2; fi
command -v python3 >/dev/null || { echo 'Python 3 is required for structured projections.' >&2; exit 2; }
exec python3 -I "$base/capture.py" "$cli" "$namespace" "$context" "$deployment" "$project" "$ark" "$setinit" "${output:-viya4-$namespace.tgz}"
