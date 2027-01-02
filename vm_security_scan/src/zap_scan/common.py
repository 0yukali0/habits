from dataclasses import dataclass

import flyte

ZAP_VERSION = "2.17.1"
ZAP_RELEASE = (
    f"https://github.com/zaproxy/zaproxy/releases/download/v{ZAP_VERSION}/"
    f"ZAP_{ZAP_VERSION}_Linux.tar.gz"
)

zap_env = flyte.TaskEnvironment(
    name="zap_scan",
    resources=flyte.Resources(cpu="2", memory="4Gi"),
    image=flyte.Image.from_debian_base(python_version=(3, 13))
    .with_apt_packages("openjdk-21-jre-headless", "curl", "ca-certificates")
    .with_commands(
        [
            f"curl -fsSL {ZAP_RELEASE} | tar -xz -C /opt",
            f"mv /opt/ZAP_{ZAP_VERSION} /opt/zap",
            "rm -f /opt/zap/plugin/webdriverlinux-*.zap",
        ]
    )
    .with_env_vars({"ZAP_HOME": "/opt/zap"})
    .with_code_bundle(),
)

RISKS = ["Informational", "Low", "Medium", "High"]


@dataclass
class Alert:
    name: str
    risk: str
    description: str
    solution: str
    urls: list[str]


@dataclass
class WebScan:
    url: str
    alerts: list[Alert]
