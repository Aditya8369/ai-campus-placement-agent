"""
Saved Reports Document Text Search Subsystem (utils/saved_reports_search.py)
=============================================================================
Enables full-text and phrase searching across all saved student documents:
resume analyses, notes, interview feedback, and application descriptions,
with contextual snippets and direct section anchor links (Issue #822).
"""

import re
from typing import Dict, Any, List, Optional


def search_saved_documents(
    query: str,
    documents: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Searches across provided documents for query terms or phrases and extracts snippet context.
    Each document format:
      {
        "id": "rep_1",
        "doc_type": "Resume Analysis" | "Interview Feedback" | "Application Notes",
        "title": "Google SWE Placement Report",
        "created_at": "2026-11-20",
        "sections": [
            {"section_name": "Skill Gaps", "text": "Missing Docker and Kubernetes experience..."},
            {"section_name": "Summary", "text": "Strong Python candidate with DSA background..."}
        ]
      }
    """
    if not query or not query.strip():
        return {"success": False, "error": "Search query is required"}

    search_term = query.strip()
    is_phrase = '"' in search_term or len(search_term.split()) > 1
    clean_term = search_term.strip('"').lower()

    doc_list = documents or []
    matches: List[Dict[str, Any]] = []

    for doc in doc_list:
        doc_id = doc.get("id", "doc_unknown")
        doc_type = doc.get("doc_type", "Saved Report")
        title = doc.get("title", "Untitled Document")

        for sec in doc.get("sections", []):
            sec_name = sec.get("section_name", "General")
            text = sec.get("text", "")

            # Match search
            text_low = text.lower()
            if clean_term in text_low:
                # Extract snippet around match
                idx = text_low.find(clean_term)
                start = max(0, idx - 40)
                end = min(len(text), idx + len(clean_term) + 50)
                snippet = ("..." if start > 0 else "") + text[start:end].strip() + ("..." if end < len(text) else "")

                # Anchor link slug
                slug = re.sub(r"[^a-zA-Z0-9_-]", "-", sec_name.lower())
                anchor_link = f"/reports/{doc_id}#{slug}"

                matches.append({
                    "document_id": doc_id,
                    "document_title": title,
                    "document_type": doc_type,
                    "section_name": sec_name,
                    "snippet": snippet,
                    "anchor_link": anchor_link,
                    "matched_term": search_term,
                })

    return {
        "success": True,
        "query": search_term,
        "is_phrase_search": is_phrase,
        "total_matches": len(matches),
        "results": matches,
    }
