#!/bin/bash
# smartctl for smartctl_exporter on macOS. The Apple SSD rejects the NVMe Error
# Information Log query (--log=error), and the exporter drops a device whose
# smartctl output contains an error, so leave that flag out.
args=()
for a in "$@"; do [[ $a == --log=error ]] || args+=("$a"); done
exec "${SMARTCTL:-smartctl}" "${args[@]}"
