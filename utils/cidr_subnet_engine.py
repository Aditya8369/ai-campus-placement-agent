import ipaddress
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

COMMON_CIDR_PRESETS: Tuple[Dict[str, str], ...] = (
    {"cidr": "192.168.10.42/24", "label": "Class C Private LAN (/24)"},
    {"cidr": "10.24.16.5/20", "label": "Campus Supernet (/20)"},
    {"cidr": "172.16.40.129/26", "label": "Department VLAN (/26)"},
    {"cidr": "198.51.100.14/30", "label": "Point-to-Point Router Link (/30)"},
)


class CidrSubnetError(Exception):
    """Raised when IPv4 CIDR or subnet split parameters fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _format_binary_octets(addr: ipaddress.IPv4Address) -> str:
    packed = int(addr)
    octets = [(packed >> shift) & 0xFF for shift in (24, 16, 8, 0)]
    return ".".join(f"{oct:08b}" for oct in octets)


def _describe_network_hosts(net: ipaddress.IPv4Network) -> Dict[str, Any]:
    prefix = net.prefixlen
    total_addresses = net.num_addresses

    if prefix == 32:
        usable_hosts = 1
        first_usable = str(net.network_address)
        last_usable = str(net.network_address)
        host_note = "/32 single-host route (RFC 3021 / loopback)"
    elif prefix == 31:
        usable_hosts = 2
        first_usable = str(net.network_address)
        last_usable = str(net.broadcast_address)
        host_note = "/31 point-to-point link (RFC 3021 — both addresses usable)"
    else:
        usable_hosts = max(0, total_addresses - 2)
        first_usable = str(ipaddress.IPv4Address(int(net.network_address) + 1))
        last_usable = str(ipaddress.IPv4Address(int(net.broadcast_address) - 1))
        host_note = f"2^{32 - prefix} - 2 = {usable_hosts:,} usable host IPs"

    return {
        "usable_hosts": usable_hosts,
        "first_usable": first_usable,
        "last_usable": last_usable,
        "usable_range": f"{first_usable} - {last_usable}",
        "host_note": host_note,
    }


def _classify_ipv4_address(addr: ipaddress.IPv4Address) -> str:
    if addr.is_loopback:
        return "Loopback (127.0.0.0/8)"
    if addr.is_link_local:
        return "Link-Local APIPA (169.254.0.0/16)"
    if addr.is_multicast:
        return "Multicast (224.0.0.0/4)"
    if addr.is_private:
        return "Private (RFC 1918)"
    if addr.is_reserved:
        return "Reserved"
    return "Public Routable"


def _compute_equal_subnet_splits(
    net: ipaddress.IPv4Network,
    desired_subnets: int,
    max_preview_rows: int = 64,
) -> Dict[str, Any]:
    if desired_subnets <= 1:
        return {
            "requested_subnets": 1,
            "actual_subnets": 1,
            "borrowed_bits": 0,
            "new_prefix": net.prefixlen,
            "new_netmask": str(net.netmask),
            "new_wildcard_mask": str(net.hostmask),
            "usable_hosts_per_subnet": _describe_network_hosts(net)["usable_hosts"],
            "truncated": False,
            "subnets": [],
        }

    borrowed_bits = int(math.ceil(math.log2(desired_subnets)))
    new_prefix = net.prefixlen + borrowed_bits
    if new_prefix > 32:
        raise CidrSubnetError(
            f"Cannot split /{net.prefixlen} into {desired_subnets} subnets "
            f"(requires /{new_prefix}, exceeding IPv4 /32 limit)."
        )

    actual_subnets = 1 << borrowed_bits
    sample_net = ipaddress.IPv4Network((net.network_address, new_prefix))
    sample_host_info = _describe_network_hosts(sample_net)

    subnet_rows: List[Dict[str, Any]] = []
    for idx, sub in enumerate(net.subnets(new_prefix=new_prefix), start=1):
        if idx > max_preview_rows:
            break
        h_info = _describe_network_hosts(sub)
        subnet_rows.append(
            {
                "index": idx,
                "cidr": str(sub),
                "network_address": str(sub.network_address),
                "first_usable": h_info["first_usable"],
                "last_usable": h_info["last_usable"],
                "broadcast_address": str(sub.broadcast_address),
                "usable_hosts": h_info["usable_hosts"],
            }
        )

    return {
        "requested_subnets": desired_subnets,
        "actual_subnets": actual_subnets,
        "borrowed_bits": borrowed_bits,
        "new_prefix": new_prefix,
        "new_netmask": str(sample_net.netmask),
        "new_wildcard_mask": str(sample_net.hostmask),
        "usable_hosts_per_subnet": sample_host_info["usable_hosts"],
        "truncated": actual_subnets > max_preview_rows,
        "subnets": subnet_rows,
    }


def analyze_cidr_and_subnets(
    raw_cidr: Any,
    desired_subnets: Any = 4,
) -> Dict[str, Any]:
    """
    Parses an IPv4 CIDR string (e.g. `192.168.10.42/24`), computes network,
    broadcast, subnet mask, wildcard mask, usable host range, binary octets,
    and equal subnet splits, and formats a Markdown reference report.
    """
    cidr_text = str(raw_cidr or "").strip()
    if not cidr_text:
        raise CidrSubnetError("Enter an IPv4 CIDR block such as '192.168.10.42/24'.")
    if "/" not in cidr_text:
        raise CidrSubnetError("Include a CIDR prefix length (e.g., '/24' in '192.168.10.42/24').")

    try:
        iface = ipaddress.IPv4Interface(cidr_text)
    except ValueError as exc:
        raise CidrSubnetError(f"Invalid IPv4 CIDR expression '{cidr_text}': {exc}") from exc

    if desired_subnets is None or str(desired_subnets).strip() == "":
        split_count = 1
    else:
        try:
            split_count = int(desired_subnets)
        except (TypeError, ValueError) as exc:
            raise CidrSubnetError("desired_subnets must be an integer between 1 and 256.") from exc

    if not (1 <= split_count <= 256):
        raise CidrSubnetError("desired_subnets must be between 1 and 256.")

    net = iface.network
    host_ip = iface.ip
    host_details = _describe_network_hosts(net)
    split_details = _compute_equal_subnet_splits(net, desired_subnets=split_count)

    is_host_network_id = host_ip == net.network_address and net.prefixlen < 31
    is_host_broadcast = host_ip == net.broadcast_address and net.prefixlen < 31

    md_lines: List[str] = [
        f"# IPv4 CIDR & Subnetting Reference: `{net.with_prefixlen}`",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Input Interface:** `{iface.with_prefixlen}` ({_classify_ipv4_address(host_ip)})",
        f"- **Network Address:** `{net.network_address}`",
        f"- **Broadcast Address:** `{net.broadcast_address}`",
        f"- **Subnet Mask:** `{net.netmask}` (`/{net.prefixlen}`)",
        f"- **Wildcard Mask (ACL):** `{net.hostmask}`",
        f"- **Usable Host Range:** `{host_details['usable_range']}` ({host_details['host_note']})",
        f"- **Total IP Addresses:** `{net.num_addresses:,}`",
        "",
        "## Binary Bit-Boundary Breakdown",
        "",
        "| Field | Dotted Decimal | 32-Bit Binary |",
        "| :--- | :--- | :--- |",
        f"| Input IP | `{host_ip}` | `{_format_binary_octets(host_ip)}` |",
        f"| Subnet Mask | `{net.netmask}` | `{_format_binary_octets(net.netmask)}` |",
        f"| Wildcard Mask | `{net.hostmask}` | `{_format_binary_octets(net.hostmask)}` |",
        f"| Network ID | `{net.network_address}` | `{_format_binary_octets(net.network_address)}` |",
        f"| Broadcast ID | `{net.broadcast_address}` | `{_format_binary_octets(net.broadcast_address)}` |",
        "",
    ]

    if split_details["subnets"]:
        md_lines.extend(
            [
                f"## Equal Subnet Splits ({split_details['actual_subnets']} x `/{split_details['new_prefix']}`)",
                "",
                f"- **Borrowed Host Bits:** `{split_details['borrowed_bits']}` bit(s) (`2^{split_details['borrowed_bits']} = {split_details['actual_subnets']}` subnets)",
                f"- **New Subnet Mask / Wildcard:** `{split_details['new_netmask']}` / `{split_details['new_wildcard_mask']}`",
                f"- **Usable Hosts per Subnet:** `{split_details['usable_hosts_per_subnet']:,}`",
                "",
                "| # | Subnet CIDR | Network ID | First Usable | Last Usable | Broadcast ID | Usable Hosts |",
                "| :---: | :--- | :--- | :--- | :--- | :--- | :---: |",
            ]
        )
        for sub in split_details["subnets"]:
            md_lines.append(
                f"| {sub['index']} | `{sub['cidr']}` | `{sub['network_address']}` | "
                f"`{sub['first_usable']}` | `{sub['last_usable']}` | `{sub['broadcast_address']}` | "
                f"{sub['usable_hosts']:,} |"
            )
        md_lines.append("")

    return {
        "input_cidr": iface.with_prefixlen,
        "canonical_network": net.with_prefixlen,
        "host_ip": str(host_ip),
        "address_scope": _classify_ipv4_address(host_ip),
        "is_host_network_id": is_host_network_id,
        "is_host_broadcast": is_host_broadcast,
        "prefix_length": net.prefixlen,
        "host_bits": 32 - net.prefixlen,
        "network_address": str(net.network_address),
        "broadcast_address": str(net.broadcast_address),
        "netmask": str(net.netmask),
        "wildcard_mask": str(net.hostmask),
        "total_addresses": net.num_addresses,
        "usable_hosts": host_details["usable_hosts"],
        "first_usable": host_details["first_usable"],
        "last_usable": host_details["last_usable"],
        "usable_range": host_details["usable_range"],
        "host_note": host_details["host_note"],
        "binary": {
            "host_ip": _format_binary_octets(host_ip),
            "netmask": _format_binary_octets(net.netmask),
            "wildcard_mask": _format_binary_octets(net.hostmask),
            "network_address": _format_binary_octets(net.network_address),
            "broadcast_address": _format_binary_octets(net.broadcast_address),
        },
        "subnet_splits": split_details,
        "markdown_export": "\n".join(md_lines),
    }