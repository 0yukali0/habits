from dataclasses import dataclass, field

import flyte

nmap_env = flyte.TaskEnvironment(
    name="nmap_scan",
    resources=flyte.Resources(cpu="500m", memory="512Mi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_apt_packages("nmap")
    .with_code_bundle(),
)

INFRASTRUCTURE_PORTS = {22, 2377, 6443, 7946, 10250}
NODE_PORTS = range(30000, 32768)


@dataclass
class Script:
    id: str
    output: str


@dataclass
class Port:
    number: int
    service: str
    product: str
    tls: bool
    scripts: list[Script] = field(default_factory=list)
