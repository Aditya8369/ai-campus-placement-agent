from typing import Any, Dict, List


BGV_DOCUMENT_CHECKLIST: List[Dict[str, str]] = [
    {
        "id": "pan_aadhaar",
        "title": "PAN Card & Aadhaar (Name/DOB Match)",
        "category": "Identity",
        "vault_url": "/document-vault?doc=pan_aadhaar",
        "note": "Ensure exact name & date-of-birth match across PAN, Aadhaar, and marksheets.",
    },
    {
        "id": "academic_marksheets",
        "title": "10th, 12th & Semester Marksheets + Provisional Degree",
        "category": "Education",
        "vault_url": "/document-vault?doc=marksheets",
        "note": "Keep consolidated/semester-wise PDFs and bonafide/provisional certificate ready.",
    },
    {
        "id": "internship_letters",
        "title": "Internship / Past Experience & Relieving Letters",
        "category": "Experience",
        "vault_url": "/document-vault?doc=experience",
        "note": "Include official HR/manager contact email and duration dates.",
    },
    {
        "id": "address_proof",
        "title": "Current & Permanent Address Proof",
        "category": "Address",
        "vault_url": "/document-vault?doc=address",
        "note": "Passport, utility bill, or bank statement within last 3 months.",
    },
    {
        "id": "uan_pf_details",
        "title": "UAN / EPF History (if previously employed)",
        "category": "Employment",
        "vault_url": "/document-vault?doc=uan",
        "note": "Freshers with no prior full-time PF can mark N/A.",
    },
]

GAP_EXPLANATION_TEMPLATES: List[Dict[str, str]] = [
    {
        "scenario": "Exam / Competitive Prep Gap",
        "template": "Between [Start Month/Year] and [End Month/Year], I focused full-time on [GATE/placement/certification] preparation while completing [Project/Course Name].",
    },
    {
        "scenario": "Medical / Family Transition",
        "template": "I took a planned break from [Start Month/Year] to [End Month/Year] to attend to a family/medical matter, which is now fully resolved.",
    },
    {
        "scenario": "Delayed University Results / Convocation",
        "template": "My final semester exams concluded in [Month/Year]; the official degree certificate is scheduled for issuance on [Date] (provisional certificate attached).",
    },
]

COMPANY_TIER_TIMELINES: List[Dict[str, str]] = [
    {
        "tier": "MNC / Enterprise IT (TCS, Infosys, Accenture, etc.)",
        "typical_duration": "2–4 weeks",
        "vendor": "Third-party (HireRight, AuthBridge, First Advantage)",
        "tip": "Submit all documents within 48 hours of portal invite to avoid joining-date delays.",
    },
    {
        "tier": "Product / Big Tech",
        "typical_duration": "1–3 weeks",
        "vendor": "Global BGV vendor + university registrar check",
        "tip": "Provide official university verification email/portal link upfront.",
    },
    {
        "tier": "Startups / Growth-Stage",
        "typical_duration": "3–10 days",
        "vendor": "Lightweight reference + ID/education check",
        "tip": "Keep 2 academic/internship referee contacts informed in advance.",
    },
]

REMINDER_SCHEDULE: List[Dict[str, str]] = [
    {"offset": "T - 21 days before joining", "action": "Upload all IDs and marksheets to Document Vault"},
    {"offset": "T - 14 days before joining", "action": "Submit BGV vendor portal form & notify referees"},
    {"offset": "T - 7 days before joining", "action": "Follow up on pending university/internship verifications"},
    {"offset": "T - 2 days before joining", "action": "Confirm BGV clearance status with HR onboarding team"},
]


def get_bgv_readiness_pack() -> Dict[str, Any]:
    """Return the complete BGV readiness pack for tracker and onboarding."""
    return {
        "tracker_stage": "BGV",
        "checklist": BGV_DOCUMENT_CHECKLIST,
        "gap_templates": GAP_EXPLANATION_TEMPLATES,
        "tier_timelines": COMPANY_TIER_TIMELINES,
        "reminder_schedule": REMINDER_SCHEDULE,
    }
