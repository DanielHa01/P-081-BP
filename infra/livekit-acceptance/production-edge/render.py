"""Render the production edge templates without reading credentials or applying infrastructure."""

import argparse
import re
from ipaddress import IPv4Address
from pathlib import Path

DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def hostname(value: str) -> str:
    labels = value.split(".")
    if len(value) > 253 or len(labels) < 2 or not all(DNS_LABEL.fullmatch(label) for label in labels):
        raise argparse.ArgumentTypeError("expected a lowercase fully qualified DNS name")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-host", type=hostname, required=True)
    parser.add_argument("--turn-host", type=hostname, required=True)
    parser.add_argument("--bind-ipv4", type=IPv4Address, required=True)
    parser.add_argument("--public-ipv4", type=IPv4Address, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.web_host == args.turn_host:
        parser.error("web and TURN need distinct SNI names")
    if any(ip.is_unspecified or ip.is_multicast for ip in (args.bind_ipv4, args.public_ipv4)):
        parser.error("unicast bind and advertised addresses are required")
    replacements = {
        "@WEB_HOST@": args.web_host,
        "@TURN_HOST@": args.turn_host,
        "@EDGE_BIND_IPV4@": str(args.bind_ipv4),
        "@PUBLIC_IPV4@": str(args.public_ipv4),
    }
    root = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ("haproxy-sni.cfg", "livekit-native.yaml"):
        template = (root / (name + ".in")).read_text(encoding="utf-8")
        for key, value in replacements.items():
            template = template.replace(key, value)
        (args.output / name).write_text(template, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
