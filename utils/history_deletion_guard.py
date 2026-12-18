"""Distinct single-item deletion vs. bulk history clearing helpers.

Provides unambiguous action labels, confirmation prompts, and scoped
deletion functions so deleting one saved item never accidentally clears
all history.
"""

from __future__ import annotations

from typing import Any, Dict, List


def build_delete_confirmation(action_type: str, item_label: str = "this saved item", total_count: int = 1) -> Dict[str, str]:
    """Return distinct, clear confirmation copy for single delete vs. clear all."""
    if action_type == "clear_all":
        return {
            "action_label": "Clear All History",
            "confirm_title": "Clear All Saved History?",
            "confirm_message": f"This will permanently remove all {total_count} saved items. This cannot be undone.",
            "severity": "danger",
        }
    return {
        "action_label": "Delete Item",
        "confirm_title": "Delete This Saved Item?",
        "confirm_message": f"Only '{item_label}' will be removed. Your other saved items will remain untouched.",
        "severity": "warning",
    }


def delete_single_history_item(items: List[Dict[str, Any]], item_id: str) -> List[Dict[str, Any]]:
    """Remove only the item matching `item_id`, leaving all other items intact."""
    target = str(item_id)
    return [item for item in (items or []) if str(item.get("id")) != target]


def clear_all_history_items(confirmed: bool) -> List[Dict[str, Any]]:
    """Clear all history only when explicitly confirmed."""
    if not confirmed:
        raise ValueError("Bulk history clear requires explicit confirmation.")
    return []
