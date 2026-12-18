"""
Structured DOCX Content Extractor (#2070)
=========================================
Extracts text from DOCX archives in natural reading order across:
  1. Headers (including header paragraphs, tables, and text boxes)
  2. Document body in top-to-bottom order:
     - Body paragraphs (preserving plain DOCX output identically)
     - Top-level and nested tables (deduplicating horizontally/vertically merged cells)
     - Text boxes (<w:txbxContent>, handling <mc:AlternateContent> Choice vs Fallback)
  3. Footers (including footer paragraphs, tables, and text boxes)
"""

from __future__ import annotations

import io
import os
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Set, Tuple, Union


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


def _iter_active_children(elem: ET.Element) -> List[ET.Element]:
    """
    Return direct child elements while resolving OOXML <mc:AlternateContent> blocks:
    prefer <mc:Choice> children and only fall back to <mc:Fallback> when no Choice exists.
    This prevents duplicate text box extraction across DrawingML + VML representations.
    """
    result: List[ET.Element] = []
    for child in elem:
        cname = _local_name(child.tag)
        if cname == "AlternateContent":
            choice_elems = [c for c in child if _local_name(c.tag) == "Choice"]
            selected = choice_elems if choice_elems else [
                c for c in child if _local_name(c.tag) == "Fallback"
            ]
            for branch in selected:
                result.extend(_iter_active_children(branch))
        elif cname == "Fallback":
            # Guard in case AlternateContent parent was bypassed
            continue
        else:
            result.append(child)
    return result


def _collect_paragraph_runs_and_textboxes(
    node: ET.Element,
    run_parts: List[str],
    textbox_elems: List[ET.Element],
) -> None:
    """Walk a <w:p> subtree collecting direct run text and embedded <w:txbxContent> elements."""
    for child in _iter_active_children(node):
        cname = _local_name(child.tag)
        if cname == "txbxContent":
            textbox_elems.append(child)
            continue
        if cname == "r":
            for r_child in _iter_active_children(child):
                rc_name = _local_name(r_child.tag)
                if rc_name == "txbxContent":
                    textbox_elems.append(r_child)
                elif rc_name in ("t", "delText"):
                    if r_child.text:
                        run_parts.append(r_child.text)
                elif rc_name == "tab":
                    run_parts.append("\t")
                elif rc_name in ("br", "cr"):
                    run_parts.append("\n")
                elif rc_name in ("drawing", "pict", "object"):
                    _find_textboxes_recursive(r_child, textbox_elems)
            continue
        if cname in ("hyperlink", "smartTag", "ins", "sdt", "sdtContent"):
            _collect_paragraph_runs_and_textboxes(child, run_parts, textbox_elems)
            continue
        if cname in ("drawing", "pict", "object"):
            _find_textboxes_recursive(child, textbox_elems)


def _find_textboxes_recursive(node: ET.Element, textbox_elems: List[ET.Element]) -> None:
    for child in _iter_active_children(node):
        if _local_name(child.tag) == "txbxContent":
            textbox_elems.append(child)
        else:
            _find_textboxes_recursive(child, textbox_elems)


def _extract_paragraph_and_embedded_lines(p_elem: ET.Element) -> Tuple[str, List[str]]:
    """Return (direct_paragraph_text, embedded_textbox_lines) for a <w:p> element."""
    run_parts: List[str] = []
    textbox_elems: List[ET.Element] = []
    _collect_paragraph_runs_and_textboxes(p_elem, run_parts, textbox_elems)

    direct_text = "".join(run_parts).strip()
    textbox_lines: List[str] = []
    seen_tb_lines: Set[str] = set()
    for txbx in textbox_elems:
        for line in _extract_container_lines(txbx):
            if line and line not in seen_tb_lines:
                seen_tb_lines.add(line)
                textbox_lines.append(line)

    return direct_text, textbox_lines


def _cell_merge_metadata(tc_elem: ET.Element) -> Tuple[int, Optional[str]]:
    """Return (grid_span, vmerge_state) for a <w:tc> element ('restart', 'continue', or None)."""
    grid_span = 1
    vmerge_state: Optional[str] = None
    for child in tc_elem:
        if _local_name(child.tag) != "tcPr":
            continue
        for prop in child:
            pname = _local_name(prop.tag)
            if pname == "gridSpan":
                val = _get_w_attr(prop, "val")
                if val:
                    try:
                        grid_span = max(1, int(val))
                    except ValueError:
                        pass
            elif pname == "vMerge":
                val = (_get_w_attr(prop, "val") or "").strip().lower()
                vmerge_state = "restart" if val == "restart" else "continue"
        break
    return grid_span, vmerge_state


def _extract_cell_content(tc_elem: ET.Element) -> Tuple[str, List[str]]:
    """Extract (direct_cell_text, nested_table_lines) from a <w:tc> element in XML order."""
    direct_lines: List[str] = []
    nested_lines: List[str] = []

    for child in _iter_active_children(tc_elem):
        cname = _local_name(child.tag)
        if cname == "p":
            direct_p, tb_lines = _extract_paragraph_and_embedded_lines(child)
            if direct_p:
                direct_lines.append(direct_p)
            direct_lines.extend(tb_lines)
        elif cname == "tbl":
            nested_lines.extend(_extract_table_lines(child))
        elif cname in ("sdt", "sdtContent"):
            nested_lines.extend(_extract_container_lines(child))

    return "\n".join(direct_lines).strip(), nested_lines


def _extract_table_lines(tbl_elem: ET.Element) -> List[str]:
    """
    Extract lines from a <w:tbl> element in row-major order, recursively handling
    nested tables and deduplicating horizontally/vertically merged cells.
    """
    lines: List[str] = []
    vmerge_col_text: Dict[int, str] = {}

    for child in _iter_active_children(tbl_elem):
        if _local_name(child.tag) != "tr":
            continue

        row_cells: List[str] = []
        row_nested_lines: List[str] = []
        col_idx = 0
        seen_tc_ids: Set[int] = set()

        for tr_child in _iter_active_children(child):
            if _local_name(tr_child.tag) != "tc":
                continue
            tc_obj_id = id(tr_child)
            if tc_obj_id in seen_tc_ids:
                continue
            seen_tc_ids.add(tc_obj_id)

            grid_span, vmerge_state = _cell_merge_metadata(tr_child)
            cell_text, nested_lines = _extract_cell_content(tr_child)

            skip_due_to_vmerge = False
            if vmerge_state == "continue":
                prev_val = vmerge_col_text.get(col_idx, "")
                if not cell_text or cell_text == prev_val:
                    skip_due_to_vmerge = True
            elif vmerge_state == "restart":
                for c_offset in range(grid_span):
                    vmerge_col_text[col_idx + c_offset] = cell_text
            else:
                for c_offset in range(grid_span):
                    vmerge_col_text.pop(col_idx + c_offset, None)

            if not skip_due_to_vmerge and cell_text:
                if not row_cells or row_cells[-1] != cell_text:
                    row_cells.append(cell_text)

            if not skip_due_to_vmerge and nested_lines:
                for nl in nested_lines:
                    if nl and (not row_nested_lines or row_nested_lines[-1] != nl):
                        row_nested_lines.append(nl)

            col_idx += grid_span

        if row_cells:
            lines.append(" | ".join(row_cells))
        if row_nested_lines:
            lines.extend(row_nested_lines)

    return lines


def _extract_container_lines(container_elem: ET.Element) -> List[str]:
    """Walk <w:body>, <w:hdr>, <w:ftr>, <w:txbxContent>, or <w:sdtContent> in order."""
    lines: List[str] = []
    for child in _iter_active_children(container_elem):
        cname = _local_name(child.tag)
        if cname == "p":
            direct_p, tb_lines = _extract_paragraph_and_embedded_lines(child)
            if direct_p:
                lines.append(direct_p)
            lines.extend(tb_lines)
        elif cname == "tbl":
            lines.extend(_extract_table_lines(child))
        elif cname in ("sdt", "sdtContent"):
            lines.extend(_extract_container_lines(child))
    return lines


def _resolve_header_footer_parts(
    zf: zipfile.ZipFile,
    names: Set[str],
) -> Tuple[List[str], List[str]]:
    """Resolve ordered header and footer XML part names via document.xml.rels when available."""
    rel_map: Dict[str, Tuple[str, str]] = {}
    rels_name = "word/_rels/document.xml.rels"
    if rels_name in names:
        try:
            rels_root = ET.fromstring(zf.read(rels_name))
            for rel in rels_root:
                if _local_name(rel.tag) != "Relationship":
                    continue
                rid = rel.attrib.get("Id") or ""
                rtype = (rel.attrib.get("Type") or "").lower()
                target = (rel.attrib.get("Target") or "").lstrip("/")
                if target and not target.startswith("word/"):
                    target = f"word/{target}"
                if rid and target in names:
                    if rtype.endswith("/header"):
                        rel_map[rid] = ("header", target)
                    elif rtype.endswith("/footer"):
                        rel_map[rid] = ("footer", target)
        except Exception:
            rel_map = {}

    header_parts: List[str] = []
    footer_parts: List[str] = []

    if rel_map and "word/document.xml" in names:
        try:
            doc_root = ET.fromstring(zf.read("word/document.xml"))
            for elem in doc_root.iter():
                ename = _local_name(elem.tag)
                if ename in ("headerReference", "footerReference"):
                    rid = _get_w_attr(elem, "id") or ""
                    resolved = rel_map.get(rid)
                    if resolved:
                        kind, target = resolved
                        if kind == "header" and target not in header_parts:
                            header_parts.append(target)
                        elif kind == "footer" and target not in footer_parts:
                            footer_parts.append(target)
        except Exception:
            pass

    for candidate in sorted(n for n in names if n.startswith("word/header") and n.endswith(".xml")):
        if candidate not in header_parts:
            header_parts.append(candidate)
    for candidate in sorted(n for n in names if n.startswith("word/footer") and n.endswith(".xml")):
        if candidate not in footer_parts:
            footer_parts.append(candidate)

    return header_parts, footer_parts


def _open_zip_readonly(
    docx_source: Union[str, os.PathLike, bytes, bytearray, io.BytesIO, Any],
) -> zipfile.ZipFile:
    if isinstance(docx_source, (bytes, bytearray)):
        return zipfile.ZipFile(io.BytesIO(bytes(docx_source)), "r")
    if hasattr(docx_source, "read") and hasattr(docx_source, "seek"):
        pos = docx_source.tell() if hasattr(docx_source, "tell") else 0
        raw = docx_source.read()
        docx_source.seek(pos)
        return zipfile.ZipFile(io.BytesIO(raw), "r")
    return zipfile.ZipFile(os.fspath(docx_source), "r")


def extract_docx_structured_lines(
    docx_source: Union[str, os.PathLike, bytes, bytearray, io.BytesIO, Any],
    *,
    max_part_bytes: Optional[int] = None,
) -> Optional[List[str]]:
    """
    Extract structured text lines from a DOCX archive in reading order:
      headers -> body (paragraphs, tables, nested tables, text boxes) -> footers.
    Returns None if ``docx_source`` is not a readable DOCX ZIP archive.
    """
    try:
        zf_ctx = _open_zip_readonly(docx_source)
    except Exception:
        return None

    with zf_ctx as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            return []

        def _read_part(part_name: str) -> bytes:
            info = zf.getinfo(part_name)
            if max_part_bytes is not None:
                with zf.open(info, "r") as handle:
                    data = handle.read(max_part_bytes + 1)
                if len(data) > max_part_bytes:
                    raise ValueError(
                        "The uploaded DOCX archive expanded beyond safe memory limits and was rejected."
                    )
                return data
            return zf.read(info)

        header_parts, footer_parts = _resolve_header_footer_parts(zf, names)

        lines: List[str] = []
        seen_header_blocks: Set[str] = set()
        for h_part in header_parts:
            try:
                h_root = ET.fromstring(_read_part(h_part))
                h_lines = _extract_container_lines(h_root)
                block_sig = "\n".join(h_lines)
                if block_sig and block_sig not in seen_header_blocks:
                    seen_header_blocks.add(block_sig)
                    lines.extend(h_lines)
            except ET.ParseError:
                continue

        doc_root = ET.fromstring(_read_part("word/document.xml"))
        body_elem = None
        for child in doc_root:
            if _local_name(child.tag) == "body":
                body_elem = child
                break
        target_root = body_elem if body_elem is not None else doc_root
        lines.extend(_extract_container_lines(target_root))

        seen_footer_blocks: Set[str] = set()
        for f_part in footer_parts:
            try:
                f_root = ET.fromstring(_read_part(f_part))
                f_lines = _extract_container_lines(f_root)
                block_sig = "\n".join(f_lines)
                if block_sig and block_sig not in seen_footer_blocks:
                    seen_footer_blocks.add(block_sig)
                    lines.extend(f_lines)
            except ET.ParseError:
                continue

        return lines


__all__ = [
    "extract_docx_structured_lines",
]
