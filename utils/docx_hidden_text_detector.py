"""
DOCX Hidden & Invisible Text Detector (#2072)
==============================================
Detects hidden ATS keyword-stuffing techniques in Word (.docx) resumes:
  1. White or near-background font colors (e.g., #FFFFFF, #FAFAFA, or matching shading)
  2. Tiny font sizes (under 5.0 pt / w:sz < 10 half-points)
  3. Hidden text attribute (<w:vanish/> or <w:specVanish/>)

Excludes hidden runs from extracted scoring text and produces a structured
audit explaining why recruiters/ATS engines flag invisible text and how many
characters are affected.
"""

from __future__ import annotations

import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

# WordprocessingML tiny-font threshold in points (w:sz is in half-points: 10 == 5.0pt)
TINY_FONT_MAX_HALF_POINTS = 9  # Strictly < 5.0 pt (up to 4.5 pt)
TINY_FONT_THRESHOLD_PT = 5.0

# Per-channel RGB proximity threshold for "white or near-background" detection
NEAR_BACKGROUND_CHANNEL_TOLERANCE = 16

HIDDEN_TEXT_RISK_EXPLANATION = (
    "Modern ATS engines strip styling and flag white, near-background, tiny, or hidden-attribute text "
    "as keyword stuffing. Recruiters frequently treat invisible text as an integrity red flag, which "
    "can lead to automatic rejection."
)

_HEX_COLOR_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")
_FALSE_VALS = frozenset({"0", "false", "off", "no"})


def _local_name(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _get_w_attr(elem: ET.Element, attr_name: str) -> Optional[str]:
    for key, val in elem.attrib.items():
        if key == attr_name or key.endswith("}" + attr_name):
            return val
    return None


def _parse_hex_rgb(raw_color: Optional[str]) -> Optional[Tuple[int, int, int]]:
    if not raw_color:
        return None
    cleaned = raw_color.strip().lower()
    if cleaned in ("auto", "none", "transparent"):
        return None
    if cleaned == "white":
        return (255, 255, 255)
    if cleaned == "black":
        return (0, 0, 0)
    match = _HEX_COLOR_RE.match(cleaned)
    if not match:
        return None
    hex_val = match.group(1)
    return (
        int(hex_val[0:2], 16),
        int(hex_val[2:4], 16),
        int(hex_val[4:6], 16),
    )


def _is_near_background(
    fg_rgb: Optional[Tuple[int, int, int]],
    bg_rgb: Tuple[int, int, int] = (255, 255, 255),
    tolerance: int = NEAR_BACKGROUND_CHANNEL_TOLERANCE,
) -> bool:
    if fg_rgb is None:
        return False
    return all(abs(fg_rgb[i] - bg_rgb[i]) <= tolerance for i in range(3))


def _extract_rpr_properties(rpr_elem: Optional[ET.Element]) -> Dict[str, Any]:
    """Extract vanish, color, fill, rStyle, and half-point font size from a <w:rPr> element."""
    props: Dict[str, Any] = {}
    if rpr_elem is None:
        return props

    for child in rpr_elem:
        name = _local_name(child.tag)
        if name in ("vanish", "specVanish"):
            val = (_get_w_attr(child, "val") or "true").strip().lower()
            props["vanish"] = val not in _FALSE_VALS
        elif name == "color":
            val = _get_w_attr(child, "val")
            if val:
                props["color"] = val.strip()
        elif name == "shd":
            fill = _get_w_attr(child, "fill")
            if fill and fill.strip().lower() not in ("auto", "none"):
                props["bg_fill"] = fill.strip()
        elif name == "highlight":
            val = (_get_w_attr(child, "val") or "").strip().lower()
            if val == "white":
                props["bg_fill"] = "FFFFFF"
        elif name == "rStyle":
            val = _get_w_attr(child, "val")
            if val:
                props["r_style"] = val.strip()
        elif name in ("sz", "szCs"):
            val = _get_w_attr(child, "val")
            if val is not None:
                try:
                    half_pts = float(val)
                    # Record smallest explicit size seen on run
                    if "sz_half_pt" not in props or half_pts < props["sz_half_pt"]:
                        props["sz_half_pt"] = half_pts
                except ValueError:
                    pass
    return props


def _extract_ppr_styles(p_elem: ET.Element) -> Tuple[Optional[str], Optional[Tuple[int, int, int]], Dict[str, Any]]:
    """Return (pStyle, paragraph_bg_rgb, paragraph_rPr_defaults) for a <w:p> element."""
    p_style = None
    para_bg: Optional[Tuple[int, int, int]] = None
    para_rpr: Dict[str, Any] = {}

    for child in p_elem:
        if _local_name(child.tag) != "pPr":
            continue
        for p_child in child:
            cname = _local_name(p_child.tag)
            if cname == "pStyle":
                val = _get_w_attr(p_child, "val")
                if val:
                    p_style = val.strip()
            elif cname == "shd":
                fill = _get_w_attr(p_child, "fill")
                parsed_bg = _parse_hex_rgb(fill)
                if parsed_bg is not None:
                    para_bg = parsed_bg
            elif cname == "rPr":
                para_rpr = _extract_rpr_properties(p_child)
        break

    return p_style, para_bg, para_rpr


def _parse_styles_map(styles_xml: Optional[bytes]) -> Dict[str, Dict[str, Any]]:
    """Parse word/styles.xml for style-level rPr formatting inheritance."""
    if not styles_xml:
        return {}
    try:
        root = ET.fromstring(styles_xml)
    except ET.ParseError:
        return {}

    styles: Dict[str, Dict[str, Any]] = {}
    for elem in root:
        if _local_name(elem.tag) != "style":
            continue
        style_id = _get_w_attr(elem, "styleId")
        if not style_id:
            continue
        based_on = None
        rpr_props: Dict[str, Any] = {}
        para_bg: Optional[Tuple[int, int, int]] = None
        for child in elem:
            cname = _local_name(child.tag)
            if cname == "basedOn":
                based_on = _get_w_attr(child, "val")
            elif cname == "rPr":
                rpr_props = _extract_rpr_properties(child)
            elif cname == "pPr":
                for pchild in child:
                    if _local_name(pchild.tag) == "shd":
                        parsed_bg = _parse_hex_rgb(_get_w_attr(pchild, "fill"))
                        if parsed_bg is not None:
                            para_bg = parsed_bg
        styles[style_id] = {
            "based_on": based_on,
            "rpr": rpr_props,
            "para_bg": para_bg,
        }
    return styles


def _resolve_style_rpr(
    style_id: Optional[str],
    styles_map: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Any], Optional[Tuple[int, int, int]]]:
    merged: Dict[str, Any] = {}
    bg: Optional[Tuple[int, int, int]] = None
    chain: List[str] = []
    seen = set()
    cur = style_id
    while cur and cur in styles_map and cur not in seen:
        seen.add(cur)
        chain.append(cur)
        cur = styles_map[cur].get("based_on")

    for sid in reversed(chain):
        entry = styles_map[sid]
        merged.update(entry.get("rpr") or {})
        if entry.get("para_bg") is not None:
            bg = entry["para_bg"]
    return merged, bg


def _extract_run_text(r_elem: ET.Element) -> str:
    parts: List[str] = []
    for node in r_elem.iter():
        tag = _local_name(node.tag)
        if tag in ("t", "delText") and node.text:
            parts.append(node.text)
        elif tag == "tab":
            parts.append("\t")
        elif tag in ("br", "cr"):
            parts.append("\n")
    return "".join(parts)


def classify_run_hidden_reasons(
    r_elem: ET.Element,
    *,
    styles_map: Optional[Dict[str, Dict[str, Any]]] = None,
    para_rpr: Optional[Dict[str, Any]] = None,
    para_style_id: Optional[str] = None,
    para_bg: Optional[Tuple[int, int, int]] = None,
    doc_bg: Tuple[int, int, int] = (255, 255, 255),
) -> List[str]:
    """
    Classify why a <w:r> element is considered hidden/invisible, if at all.

    Returns a list of matched reason keys from:
      - "hidden_attribute"
      - "tiny_font"
      - "white_or_near_background"
    """
    s_map = styles_map or {}
    effective_rpr: Dict[str, Any] = {}
    effective_bg: Tuple[int, int, int] = doc_bg

    if para_style_id:
        p_style_rpr, p_style_bg = _resolve_style_rpr(para_style_id, s_map)
        effective_rpr.update(p_style_rpr)
        if p_style_bg is not None:
            effective_bg = p_style_bg

    if para_rpr:
        effective_rpr.update(para_rpr)
    if para_bg is not None:
        effective_bg = para_bg

    direct_rpr_elem = None
    for child in r_elem:
        if _local_name(child.tag) == "rPr":
            direct_rpr_elem = child
            break
    direct_rpr = _extract_rpr_properties(direct_rpr_elem)

    r_style_id = direct_rpr.get("r_style")
    if r_style_id:
        r_style_rpr, r_style_bg = _resolve_style_rpr(r_style_id, s_map)
        effective_rpr.update(r_style_rpr)
        if r_style_bg is not None:
            effective_bg = r_style_bg

    effective_rpr.update(direct_rpr)

    run_bg_override = _parse_hex_rgb(effective_rpr.get("bg_fill"))
    if run_bg_override is not None:
        effective_bg = run_bg_override

    reasons: List[str] = []
    if effective_rpr.get("vanish") is True:
        reasons.append("hidden_attribute")

    sz_half_pt = effective_rpr.get("sz_half_pt")
    if sz_half_pt is not None and sz_half_pt <= TINY_FONT_MAX_HALF_POINTS:
        reasons.append("tiny_font")

    fg_rgb = _parse_hex_rgb(effective_rpr.get("color"))
    if _is_near_background(fg_rgb, effective_bg):
        reasons.append("white_or_near_background")

    return reasons


def extract_visible_text_from_paragraph_element(
    p_elem: ET.Element,
    *,
    styles_map: Optional[Dict[str, Dict[str, Any]]] = None,
    doc_bg: Tuple[int, int, int] = (255, 255, 255),
) -> str:
    """Extract only visible (non-hidden) text from a WordprocessingML <w:p> element."""
    p_style_id, para_bg, para_rpr = _extract_ppr_styles(p_elem)
    parts: List[str] = []
    for child in p_elem.iter():
        if _local_name(child.tag) == "r":
            run_text = _extract_run_text(child)
            if not run_text:
                continue
            reasons = classify_run_hidden_reasons(
                child,
                styles_map=styles_map,
                para_rpr=para_rpr,
                para_style_id=p_style_id,
                para_bg=para_bg,
                doc_bg=doc_bg,
            )
            if reasons:
                continue
            parts.append(run_text)
    return "".join(parts)


def _open_docx_zip(docx_source: Union[str, Path, bytes, bytearray, io.BytesIO]) -> zipfile.ZipFile:
    if isinstance(docx_source, (bytes, bytearray)):
        return zipfile.ZipFile(io.BytesIO(docx_source), "r")
    if hasattr(docx_source, "read"):
        pos = docx_source.tell() if hasattr(docx_source, "tell") else None
        raw = docx_source.read()
        if pos is not None and hasattr(docx_source, "seek"):
            docx_source.seek(pos)
        return zipfile.ZipFile(io.BytesIO(raw), "r")
    return zipfile.ZipFile(os.fspath(docx_source), "r")


def load_docx_style_context(
    docx_source: Union[str, Path, bytes, bytearray, io.BytesIO]
) -> Tuple[Dict[str, Dict[str, Any]], Tuple[int, int, int]]:
    """Load parsed styles.xml map and document background RGB color from a DOCX archive."""
    try:
        with _open_docx_zip(docx_source) as zf:
            styles_xml = zf.read("word/styles.xml") if "word/styles.xml" in zf.namelist() else None
            styles_map = _parse_styles_map(styles_xml)
            doc_bg = (255, 255, 255)
            if "word/document.xml" in zf.namelist():
                try:
                    doc_root = ET.fromstring(zf.read("word/document.xml"))
                    for child in doc_root:
                        if _local_name(child.tag) == "background":
                            parsed = _parse_hex_rgb(_get_w_attr(child, "color"))
                            if parsed is not None:
                                doc_bg = parsed
                            break
                except ET.ParseError:
                    pass
            return styles_map, doc_bg
    except Exception:
        return {}, (255, 255, 255)


def _walk_part_paragraphs(
    xml_bytes: bytes,
    styles_map: Dict[str, Dict[str, Any]],
    doc_bg: Tuple[int, int, int],
    *,
    stats: Dict[str, Any],
    visible_lines: List[str],
    collect_visible: bool = True,
) -> None:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return

    # Check document-level background element if present
    for child in root:
        if _local_name(child.tag) == "background":
            parsed = _parse_hex_rgb(_get_w_attr(child, "color"))
            if parsed is not None:
                doc_bg = parsed
            break

    for p_elem in root.iter():
        if _local_name(p_elem.tag) != "p":
            continue
        p_style_id, para_bg, para_rpr = _extract_ppr_styles(p_elem)
        visible_parts: List[str] = []
        for node in p_elem.iter():
            if _local_name(node.tag) != "r":
                continue
            run_text = _extract_run_text(node)
            if not run_text:
                continue
            reasons = classify_run_hidden_reasons(
                node,
                styles_map=styles_map,
                para_rpr=para_rpr,
                para_style_id=p_style_id,
                para_bg=para_bg,
                doc_bg=doc_bg,
            )
            if reasons:
                non_ws = run_text.strip()
                if non_ws:
                    char_count = len(non_ws)
                    stats["hidden_run_count"] += 1
                    stats["affected_chars"] += char_count
                    for reason in reasons:
                        cat = stats["categories"][reason]
                        cat["runs"] += 1
                        cat["chars"] += char_count
                continue
            visible_parts.append(run_text)

        if collect_visible:
            line = "".join(visible_parts).strip()
            if line:
                visible_lines.append(line)


def inspect_docx_hidden_text(
    docx_source: Union[str, Path, bytes, bytearray, io.BytesIO]
) -> Dict[str, Any]:
    """
    Inspect a DOCX file or stream for white/near-background, tiny, or hidden-attribute runs.

    Returns a structured report containing:
      - detected: bool
      - affected_chars: int
      - hidden_run_count: int
      - categories: dict per detection method with {runs, chars}
      - reasons: human-readable trigger descriptions
      - risk_explanation: clear ATS/recruiter risk explanation
      - summary: human-readable summary mentioning affected character count
      - visible_text: visible text extracted cleanly with hidden runs excluded
    """
    stats: Dict[str, Any] = {
        "hidden_run_count": 0,
        "affected_chars": 0,
        "categories": {
            "white_or_near_background": {"runs": 0, "chars": 0},
            "tiny_font": {"runs": 0, "chars": 0},
            "hidden_attribute": {"runs": 0, "chars": 0},
        },
    }
    visible_lines: List[str] = []

    try:
        with _open_docx_zip(docx_source) as zf:
            names = set(zf.namelist())
            styles_xml = zf.read("word/styles.xml") if "word/styles.xml" in names else None
            styles_map = _parse_styles_map(styles_xml)
            doc_bg = (255, 255, 255)

            if "word/document.xml" in names:
                doc_xml = zf.read("word/document.xml")
                try:
                    doc_root = ET.fromstring(doc_xml)
                    for child in doc_root:
                        if _local_name(child.tag) == "background":
                            parsed = _parse_hex_rgb(_get_w_attr(child, "color"))
                            if parsed is not None:
                                doc_bg = parsed
                            break
                except ET.ParseError:
                    pass
                _walk_part_paragraphs(
                    doc_xml,
                    styles_map,
                    doc_bg,
                    stats=stats,
                    visible_lines=visible_lines,
                    collect_visible=True,
                )

            extra_parts = sorted(
                n
                for n in names
                if n.startswith(("word/header", "word/footer")) and n.endswith(".xml")
            )
            for part_name in extra_parts:
                _walk_part_paragraphs(
                    zf.read(part_name),
                    styles_map,
                    doc_bg,
                    stats=stats,
                    visible_lines=visible_lines,
                    collect_visible=False,
                )
    except Exception:
        pass

    reasons: List[str] = []
    if stats["categories"]["white_or_near_background"]["runs"] > 0:
        c = stats["categories"]["white_or_near_background"]["chars"]
        reasons.append(f"white or near-background font color ({c} chars)")
    if stats["categories"]["tiny_font"]["runs"] > 0:
        c = stats["categories"]["tiny_font"]["chars"]
        reasons.append(f"tiny font size (< {TINY_FONT_THRESHOLD_PT:g} pt, {c} chars)")
    if stats["categories"]["hidden_attribute"]["runs"] > 0:
        c = stats["categories"]["hidden_attribute"]["chars"]
        reasons.append(f"Word hidden text attribute (vanish, {c} chars)")

    affected_chars = stats["affected_chars"]
    detected = stats["hidden_run_count"] > 0 and affected_chars > 0

    if detected:
        summary = (
            f"Detected {affected_chars} character(s) of hidden or invisible text "
            f"({'; '.join(reasons)}). {HIDDEN_TEXT_RISK_EXPLANATION}"
        )
    else:
        summary = "No white, tiny, or hidden-attribute text detected."

    return {
        "detected": detected,
        "affected_chars": affected_chars,
        "hidden_run_count": stats["hidden_run_count"],
        "categories": stats["categories"],
        "reasons": reasons,
        "risk_explanation": HIDDEN_TEXT_RISK_EXPLANATION if detected else "",
        "summary": summary,
        "visible_text": "\n".join(visible_lines).strip(),
    }


__all__ = [
    "HIDDEN_TEXT_RISK_EXPLANATION",
    "NEAR_BACKGROUND_CHANNEL_TOLERANCE",
    "TINY_FONT_MAX_HALF_POINTS",
    "TINY_FONT_THRESHOLD_PT",
    "classify_run_hidden_reasons",
    "extract_visible_text_from_paragraph_element",
    "inspect_docx_hidden_text",
    "load_docx_style_context",
]
