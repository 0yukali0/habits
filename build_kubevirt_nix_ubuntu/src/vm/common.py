import pathlib
from dataclasses import dataclass

import flyte

WORKSPACE_ROOT = pathlib.Path(__file__).parent.parent.parent
NAMESPACE = "vms"
SERVICE_ACCOUNT = "vm-builder"
LABEL = "habits.dev/vm"
UBUNTU_ANNOTATION = "habits.dev/ubuntu"
SSH_USER = "ubuntu"
NO_PACKAGES = "pkgs: with pkgs; [ ]"

NIX_VERSION = "2.36.1"
HELM_VERSION = "v4.3.3"
K3S_VERSION = "v1.37.4+k3s1"
K3S_CLUSTER_CIDR = "10.200.0.0/16"
K3S_SERVICE_CIDR = "10.201.0.0/16"
K3S_CLUSTER_DNS = "10.201.0.10"
SWARM_ADDR_POOL = "10.202.0.0/16"

NETWORK_DATA = """\
version: 2
ethernets:
  primary:
    match:
      name: en*
    dhcp4: true
"""

vm_env = flyte.TaskEnvironment(
    name="kubevirt_vm",
    resources=flyte.Resources(cpu="500m", memory="512Mi"),
    service_account=SERVICE_ACCOUNT,
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_uv_project(
        pyproject_file=WORKSPACE_ROOT / "pyproject.toml",
        extra_args="--only-group vm",
    )
    .with_code_bundle(),
)

SYSTEM_NIX = """\
let
  pkgs = import (builtins.fetchTarball "https://channels.nixos.org/@CHANNEL@/nixexprs.tar.xz") {
    config.allowUnfree = true;
  };
in
pkgs.buildEnv {
  name = "vm-packages";
  paths = (import ./packages.nix) pkgs;
}
"""

WAIT_NETWORK = """\
for _ in 1 2 3; do
  curl -sSIL --max-time 10 --retry 30 --retry-delay 5 --retry-all-errors -o /dev/null "$URL"
done
"""

INSTALL_DOCKER = """\
export DEBIAN_FRONTEND=noninteractive
if ! command -v docker >/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  . /etc/os-release
  echo "deb [signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu" \\
    "$VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
  apt-get -o DPkg::Lock::Timeout=600 update
  apt-get -o DPkg::Lock::Timeout=600 install -y \\
    docker-ce docker-ce-cli containerd.io docker-compose-plugin
fi
usermod -aG docker "$SSH_USER"
"""

INIT_SWARM = """\
if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != active ]; then
  address=$(ip -4 route get 1.1.1.1 | sed -n 's/.* src \\([0-9.]*\\).*/\\1/p')
  docker swarm init --advertise-addr "$address" --default-addr-pool "$SWARM_ADDR_POOL"
fi
"""

INSTALL_K3S = """\
if [ ! -f /etc/systemd/system/k3s.service ]; then
  curl -fsSL https://get.k3s.io -o /tmp/install-k3s.sh
  INSTALL_K3S_SKIP_START=true INSTALL_K3S_VERSION="$K3S_VERSION" sh /tmp/install-k3s.sh server \\
    --cluster-cidr "$K3S_CLUSTER_CIDR" --service-cidr "$K3S_SERVICE_CIDR" \\
    --cluster-dns "$K3S_CLUSTER_DNS" --tls-san "$VM_HOST" --disable traefik \\
    --write-kubeconfig-mode 0640 --write-kubeconfig-group "$SSH_USER"
fi
systemctl start --no-block k3s
ready=
for _ in $(seq 120); do
  if k3s kubectl wait --for=condition=Ready node --all --timeout=5s 2>/dev/null; then
    ready=1
    break
  fi
  sleep 5
done
if [ -z "$ready" ]; then
  systemctl status k3s --no-pager --lines=0 || true
  journalctl --unit k3s --no-pager --lines=60
  exit 1
fi
"""

INSTALL_HELM = """\
if [ "$(helm version --template '{{.Version}}' 2>/dev/null)" != "$HELM_VERSION" ]; then
  archive="helm-$HELM_VERSION-linux-$(dpkg --print-architecture).tar.gz"
  cd "$(mktemp -d)"
  curl -fsSLO "https://get.helm.sh/$archive"
  curl -fsSL "https://get.helm.sh/$archive.sha256sum" | sha256sum --check
  tar -xzf "$archive" --strip-components=1
  install -m 0755 helm /usr/local/bin/helm
fi
"""

INSTALL_NIX = """\
if [ ! -x /nix/var/nix/profiles/default/bin/nix ]; then
  curl -fsSL "https://releases.nixos.org/nix/nix-$NIX_VERSION/install" -o /tmp/install-nix.sh
  sh /tmp/install-nix.sh --daemon --yes
fi
/nix/var/nix/profiles/default/bin/nix-env --profile /nix/var/nix/profiles/vm-packages \\
  --file /etc/nix/system.nix --set
echo 'export PATH=/nix/var/nix/profiles/vm-packages/bin:$PATH' > /etc/profile.d/vm-packages.sh
"""

VERSIONS = """\
. /etc/os-release
echo "$PRETTY_NAME"
if command -v docker >/dev/null; then
  docker --version
  docker compose version
  echo "swarm $(docker info --format '{{.Swarm.LocalNodeState}}')"
fi
if command -v k3s >/dev/null; then
  k3s --version | head -1
fi
if command -v helm >/dev/null; then
  echo "helm $(helm version --short)"
fi
/nix/var/nix/profiles/default/bin/nix --version
/nix/var/nix/profiles/default/bin/nix-store --query --references \\
  /nix/var/nix/profiles/vm-packages | sed 's|^/nix/store/[^-]*-||'
"""


@dataclass
class Vm:
    name: str
    namespace: str
    ubuntu: str
    host: str
