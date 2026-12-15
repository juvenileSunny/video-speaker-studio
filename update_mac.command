#!/bin/bash
cd -- "$(dirname -- "$0")"
/bin/bash ./vss.sh update
result=$?
if [ "$result" -ne 0 ]; then read -r -p 'Press Return to close...' unused; fi
exit "$result"
