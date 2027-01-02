import json
import subprocess

import asyncssh
import pytest

from services import common as services_common
from services.common import Services
from services.utils import check_url, normalize_url, parse_chart, render
from vm import common
from vm.common import Vm
from vm.utils import (
    Cluster,
    cloud_init,
    generate_keys,
    image_url,
    owned,
    script,
    secret_manifest,
    service_manifest,
    validate,
    vm_manifest,
)


def test_validate():
    validate("dev-1", "24.04", "nixos-26.11")
    for bad in (
        ("Dev", "24.04", "nixos-26.11"),
        ("a" * 41, "24.04", "nixos-26.11"),
        ("dev", "noble", "nixos-26.11"),
        ("dev", "24.04", 'x"/../y'),
    ):
        with pytest.raises(ValueError):
            validate(*bad)


def test_image_url():
    assert image_url("24.04", "arm64") == (
        "https://cloud-images.ubuntu.com/releases/24.04/release/"
        "ubuntu-24.04-server-cloudimg-arm64.img"
    )


def test_vm_manifest_references():
    vm = vm_manifest("dev", "24.04", "arm64", cpu=2, memory="4Gi", disk="30Gi")
    template = vm["spec"]["template"]
    volumes = {v["name"]: v for v in template["spec"]["volumes"]}
    data_volume = vm["spec"]["dataVolumeTemplates"][0]
    assert volumes["root"]["dataVolume"]["name"] == data_volume["metadata"]["name"]
    assert volumes["cloud-init"]["cloudInitNoCloud"]["secretRef"]["name"] == "dev-cloud-init"
    assert "macaddress" not in volumes["cloud-init"]["cloudInitNoCloud"]["networkData"]
    assert {d["name"] for d in template["spec"]["domain"]["devices"]["disks"]} == set(volumes)
    assert service_manifest("dev")["spec"]["selector"] == template["metadata"]["labels"]


def test_cloud_init_installs_generated_keys():
    keys = generate_keys()
    header, body = cloud_init("dev", keys).split("\n", 1)
    data = json.loads(body)
    assert header == "#cloud-config"
    assert data["ssh_authorized_keys"] == [keys["id_ed25519.pub"]]
    host = asyncssh.import_private_key(data["ssh_keys"]["ed25519_private"])
    assert host.export_public_key().decode().strip() == keys["host_ed25519.pub"]


def test_owned():
    manifest = secret_manifest("dev-access", "dev", {"a": "b"})
    result = owned(manifest, {"metadata": {"name": "dev", "uid": "1"}})
    assert result["metadata"]["ownerReferences"][0]["uid"] == "1"
    assert "ownerReferences" not in manifest["metadata"]


def test_script_quotes_environment():
    value = 'a b\'; $(exit 3) "c"'
    result = subprocess.run(
        ["bash", "-s"],
        input=script('printf %s "$X"', X=value),
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout == value


@pytest.mark.parametrize(
    "body",
    [
        common.WAIT_NETWORK,
        common.INSTALL_DOCKER,
        common.INIT_SWARM,
        common.INSTALL_K3S,
        common.INSTALL_HELM,
        common.INSTALL_NIX,
        common.VERSIONS,
        services_common.DEPLOY_HELM,
        services_common.DEPLOY_SWARM,
        services_common.DEPLOY_COMPOSE,
        services_common.DEPLOY_KUSTOMIZE,
    ],
)
def test_scripts_parse(body):
    subprocess.run(["bash", "-n"], input=script(body), text=True, check=True)


def test_render_escapes_and_skips_empty():
    page = render(Vm("dev", "vms", "24.04", "h"), "v1", Services(docker_compose="<script>"))
    assert "&lt;script&gt;" in page and "<script>" not in page
    assert "Swarm" not in page


def test_normalize_url():
    github = "https://github.com/o/r"
    assert normalize_url(f"{github}/tree/main/a/b/") == f"{github}//a/b?ref=main"
    assert (
        normalize_url(f" {github}/blob/main/a/c.yaml ")
        == "https://raw.githubusercontent.com/o/r/main/a/c.yaml"
    )
    for url in ("", f"{github}//a?ref=x/y", "oci://ghcr.io/o/chart"):
        assert normalize_url(url) == url


def test_check_url():
    check_url("x", "")
    check_url("x", "https://a.example/b.yaml")
    for bad in ("compose.yaml", "file:///etc/passwd", "oci://ghcr.io/o/c", "https:///b"):
        with pytest.raises(ValueError):
            check_url("x", bad)


def test_parse_chart():
    assert parse_chart("https://github.com/o/r//charts/a?ref=x/y") == (
        "https://github.com/o/r",
        "charts/a",
        "x/y",
    )
    assert parse_chart("https://github.com/o/r//a") == ("https://github.com/o/r", "a", "HEAD")
    for url in ("oci://ghcr.io/o/chart", "https://a.example/c-1.0.tgz"):
        assert parse_chart(url) == ("", url, "")
    with pytest.raises(ValueError):
        parse_chart("https://github.com/o/r")


def test_status_explains_unschedulable():
    cluster = Cluster.__new__(Cluster)
    condition = {"type": "PodScheduled", "status": "False", "message": "Insufficient memory"}
    objects = {
        "virtualmachines": {
            "status": {"printableStatus": "ErrorUnschedulable", "conditions": [condition]}
        }
    }
    cluster._kubevirt = lambda name, plural, group, version: objects.get(plural)
    assert cluster.status("a") == "VM ErrorUnschedulable, disk Pending - Insufficient memory"
