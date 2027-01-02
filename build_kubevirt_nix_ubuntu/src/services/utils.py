import html
import re
from urllib.parse import parse_qs, urlsplit

from services.common import Services
from vm.common import Vm


def normalize_url(url: str) -> str:
    """Turn a GitHub page of a file or directory into a URL the VM can fetch."""
    url = url.strip()
    page = re.fullmatch(r"https://github\.com/([^/]+/[^/]+)/(blob|tree)/([^/]+)/([^?#]+)", url)
    if not page:
        return url
    repo, kind, ref, path = page.groups()
    if kind == "blob":
        return f"https://raw.githubusercontent.com/{repo}/{ref}/{path}"
    return f"https://github.com/{repo}//{path.rstrip('/')}?ref={ref}"


def check_url(name: str, url: str, schemes: tuple[str, ...] = ("http", "https")) -> None:
    parts = urlsplit(url)
    if url and (parts.scheme not in schemes or not parts.netloc):
        raise ValueError(f"{name} must be a {' or '.join(schemes)} URL, got {url!r}")


def parse_chart(url: str) -> tuple[str, str, str]:
    """Return (git repository, chart, git ref); a packaged or OCI chart has no repository.

    A chart in git is `https://<repository>//<directory>?ref=<branch, tag or commit>`.
    """
    parts = urlsplit(url)
    repo, separator, path = parts.path.partition("//")
    if parts.scheme == "oci" or not separator:
        if parts.scheme != "oci" and not parts.path.endswith(".tgz"):
            raise ValueError(
                f"helm_url must be oci://..., a .tgz or https://<repository>//<directory>: {url!r}"
            )
        return "", url, ""
    ref = parse_qs(parts.query).get("ref", ["HEAD"])[0]
    return f"{parts.scheme}://{parts.netloc}{repo}", path, ref


def render(vm: Vm, versions: str, services: Services) -> str:
    sections = {
        "Installed": versions,
        "Helm": services.helm,
        "Kustomize": services.kustomize,
        "Docker Compose": services.docker_compose,
        "Docker Swarm": services.docker_swarm,
    }
    body = "".join(
        f"<h3>{title}</h3><pre>{html.escape(text)}</pre>"
        for title, text in sections.items()
        if text
    )
    return f"<h2>{html.escape(vm.name)}</h2><p>{html.escape(vm.host)}</p>{body}"
