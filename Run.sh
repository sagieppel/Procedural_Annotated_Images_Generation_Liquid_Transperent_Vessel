#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${BLENDER:-blender}" -b --factory-startup --python-exit-code 1 -P "$root/main.py" -- "$@"
