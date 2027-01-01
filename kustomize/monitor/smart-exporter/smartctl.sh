#!/bin/bash
args=()
for a in "$@"; do [[ $a == --log=error ]] || args+=("$a"); done
exec "${SMARTCTL:-smartctl}" "${args[@]}"
