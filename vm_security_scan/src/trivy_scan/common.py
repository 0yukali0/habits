import pathlib
from dataclasses import dataclass

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent
VM_NAMESPACE = "vms"
SSH_USER = "ubuntu"
TRIVY_VERSION = "0.77.0"
SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]

trivy_env = flyte.TaskEnvironment(
    name="trivy_scan",
    resources=flyte.Resources(cpu="500m", memory="512Mi"),
    service_account="vm-builder",
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group trivy",
    )
    .with_code_bundle(),
)

TEMPLATE = (
    '{{ range . }}{{ .Target | toJson }}{{ "\\n" }}{{ range .Vulnerabilities }}'
    "{{ list .VulnerabilityID .Severity .PkgName .InstalledVersion .FixedVersion .Title | toJson }}"
    '{{ "\\n" }}{{ end }}{{ end }}'
)

SCAN = """\
work=$(mktemp -d /var/tmp/trivy.XXXXXX)
trap 'rm -rf "$work"' EXIT
case "$(dpkg --print-architecture)" in
  arm64) platform=Linux-ARM64 ;;
  amd64) platform=Linux-64bit ;;
  *) echo "Trivy has no build for this architecture"; exit 1 ;;
esac
release="https://github.com/aquasecurity/trivy/releases/download/v$TRIVY_VERSION"
archive="trivy_${TRIVY_VERSION}_$platform.tar.gz"
cd "$work"
curl -fsSLO --retry 3 "$release/$archive"
curl -fsSL --retry 3 "$release/trivy_${TRIVY_VERSION}_checksums.txt" \\
  | grep " $archive\\$" | sha256sum --check
tar -xzf "$archive" trivy
export TMPDIR="$work"
nice ./trivy rootfs / --pkg-types os --scanners vuln --cache-dir "$work/cache" \\
  --format template --template "$TEMPLATE" --output "$work/report" --timeout 30m --no-progress \\
  --skip-dirs /proc --skip-dirs /sys --skip-dirs /dev --skip-dirs /run --skip-dirs "$work" \\
  --skip-dirs /nix --skip-dirs /var/lib/docker --skip-dirs /var/lib/containerd \\
  --skip-dirs /var/lib/rancher
install -D -m 0600 "$work/report" "$REPORT"
"""


@dataclass
class Vulnerability:
    id: str
    severity: str
    packages: list[str]
    installed: str
    fixed: str
    title: str


@dataclass
class CveScan:
    trivy_version: str
    os: str
    vulnerabilities: list[Vulnerability]
