#!/bin/sh
# Run from the user's original project, or pass that path as the first argument.
set -eu
here=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
for runtime in python3.15 python3.14 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
    if command -v "$runtime" >/dev/null 2>&1 && "$runtime" -IB -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
        bindir=$(dirname "$(command -v "$runtime")")
        PATH="$bindir:$PATH"
        export PATH
        exec "$runtime" -IB "$here/project_setup.py" "$@"
    fi
done
echo "No compatible runtime found. Setup requires an existing Python 3.9+ installation." >&2
exit 1
