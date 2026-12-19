"""vCard (.vcf) mentor contact parser."""

from __future__ import annotations

from typing import Dict, List


def parse_vcard_contacts(vcf_text: str) -> List[Dict[str, str]]:
    """Parse FN, EMAIL, and ORG fields from vCard text for manual review."""
    contacts: List[Dict[str, str]] = []
    current: Dict[str, str] = {}
    for raw_line in (vcf_text or "").splitlines():
        line = raw_line.strip()
        if line.upper() == "BEGIN:VCARD":
            current = {}
        elif line.upper() == "END:VCARD":
            if current:
                contacts.append(current)
            current = {}
        elif line.upper().startswith("FN:"):
            current["name"] = line[3:].strip()
        elif line.upper().startswith("EMAIL"):
            parts = line.split(":", 1)
            if len(parts) == 2:
                current["email"] = parts[1].strip()
        elif line.upper().startswith("ORG:"):
            current["organization"] = line[4:].strip()
    return contacts
