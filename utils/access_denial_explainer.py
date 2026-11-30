"""
Access Denial Explanation Subsystem (utils/access_denial_explainer.py)
======================================================================
Provides plain-English explanations, missing requirements, and exact actionable
remedies when a student or user encounters restricted access (login required,
email unverified, missing consent, tier/quota limits, or incomplete profile).
Prevents generic 403 / blank page dropoffs (Issue #809).
"""

from typing import Dict, Any, List, Optional

RESTRICTION_REASONS = {
    "login_required": {
        "title": "Sign-In Required",
        "description": "This feature requires an active student account to save your progress and personalized recommendations.",
        "action_label": "Sign In or Register",
        "action_url": "/login",
        "icon": "lock",
    },
    "email_unverified": {
        "title": "Email Verification Pending",
        "description": "Your account email has not been verified yet. Placement drive notifications and confidential reports require a verified email.",
        "action_label": "Resend Verification Email",
        "action_url": "/verify-email",
        "icon": "mail",
    },
    "consent_missing": {
        "title": "Data Processing Consent Needed",
        "description": "To analyze your resume and match with campus recruiters, your consent for privacy and data processing is required.",
        "action_label": "Review & Grant Consent",
        "action_url": "/settings#privacy",
        "icon": "shield-check",
    },
    "incomplete_profile": {
        "title": "Profile Information Missing",
        "description": "Key profile details such as your graduation year, degree branch, or target role are incomplete.",
        "action_label": "Complete Placement Profile",
        "action_url": "/profile",
        "icon": "user-check",
    },
    "quota_exceeded": {
        "title": "Daily AI Analysis Limit Reached",
        "description": "You have reached your daily quota for AI-powered mock interviews and resume analyses. Your quota resets tomorrow at midnight.",
        "action_label": "View Usage Details",
        "action_url": "/settings#usage",
        "icon": "clock",
    },
    "admin_only": {
        "title": "Campus Placement Cell Access Only",
        "description": "This administration portal is restricted to authorized college placement officers and staff members.",
        "action_label": "Return to Student Dashboard",
        "action_url": "/dashboard",
        "icon": "shield-alert",
    },
}


def explain_access_denial(
    reason_code: str,
    feature_name: Optional[str] = None,
    current_user_state: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Returns a structured, user-friendly explanation of why a feature is inaccessible
    and the concrete next step to unlock it.
    """
    feature = feature_name or "this feature"
    info = RESTRICTION_REASONS.get(reason_code.lower())

    if not info:
        info = {
            "title": "Access Restricted",
            "description": f"You do not currently have permission to access {feature}. Please ensure all prerequisites are completed.",
            "action_label": "Go to Dashboard",
            "action_url": "/dashboard",
            "icon": "help-circle",
        }

    user_state = current_user_state or {}
    custom_action_url = info["action_url"]
    if reason_code == "login_required" and feature_name:
        custom_action_url = f"/login?next={feature_name.lower().replace(' ', '-')}"

    return {
        "success": True,
        "feature_name": feature,
        "reason_code": reason_code.lower(),
        "title": info["title"],
        "explanation": f"You cannot access {feature} because: {info['description']}",
        "plain_english_reason": info["description"],
        "recommended_action": {
            "label": info["action_label"],
            "url": custom_action_url,
            "icon": info["icon"],
        },
        "user_state_summary": {
            "is_logged_in": user_state.get("is_authenticated", False),
            "email_verified": user_state.get("email_verified", False),
            "has_consent": user_state.get("has_consent", False),
        },
    }
