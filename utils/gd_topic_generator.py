"""
Mock Group Discussion (GD) Topic Generator (utils/gd_topic_generator.py)
=========================================================================
Generates categorized Group Discussion topics with key talking points,
common misconceptions, and scoring rubrics. Supports random topic selection,
category filtering, and timed session preparation. (Issue #805)
"""

import random
from typing import Dict, Any, List, Optional

# ---------------------------------------------------------------------------
# Topic database
# ---------------------------------------------------------------------------

GD_TOPICS: List[Dict[str, Any]] = [
    # ── Technology ──────────────────────────────────────────────────────────
    {
        "id": "gd_tech_01",
        "title": "Artificial Intelligence will replace more jobs than it creates",
        "category": "Technology",
        "difficulty": "Medium",
        "key_talking_points": [
            "Historical precedent: industrial revolutions created net new jobs",
            "AI currently displaces routine cognitive tasks (data entry, basic analysis)",
            "New roles: prompt engineers, AI trainers, ethics auditors",
            "Developing economies may be disproportionately affected",
            "Reskilling and social safety nets as policy responses",
        ],
        "common_misconceptions": [
            "AI will make all white-collar jobs obsolete immediately",
            "Only low-skill jobs are at risk",
        ],
        "pro_arguments": [
            "Automation of repetitive tasks frees humans for creative work",
            "AI can handle dangerous environments reducing workplace injuries",
        ],
        "con_arguments": [
            "Transition period will cause significant short-term unemployment",
            "Reskilling takes years; displaced workers may not adapt quickly enough",
        ],
        "scoring_rubric": {
            "content_accuracy": "Cite statistics on jobs displaced vs created",
            "communication": "Initiate, involve quieter members, summarise",
            "reasoning": "Use cause-effect chains, avoid blanket statements",
        },
    },
    {
        "id": "gd_tech_02",
        "title": "Should social media platforms be regulated by the government?",
        "category": "Technology",
        "difficulty": "Medium",
        "key_talking_points": [
            "Freedom of speech vs. harm from misinformation",
            "GDPR and data privacy regulations as a model",
            "Self-regulation failures (Cambridge Analytica, election interference)",
            "Chilling effect on political discourse if over-regulated",
            "Role of independent regulatory bodies",
        ],
        "common_misconceptions": [
            "Regulation always leads to censorship",
            "Platforms are entirely neutral and passive",
        ],
        "pro_arguments": [
            "Unchecked misinformation poses public health and democratic risks",
            "Users lack power to protect their own data without regulatory help",
        ],
        "con_arguments": [
            "Government regulation risks political abuse and censorship",
            "Global platforms cannot comply with contradictory national laws",
        ],
        "scoring_rubric": {
            "content_accuracy": "Reference actual laws and case studies",
            "communication": "Listen actively, build on others' points",
            "reasoning": "Balance both sides before concluding",
        },
    },
    # ── Current Affairs ─────────────────────────────────────────────────────
    {
        "id": "gd_ca_01",
        "title": "India's digital public infrastructure as a model for the world",
        "category": "Current Affairs",
        "difficulty": "Medium",
        "key_talking_points": [
            "UPI, Aadhaar, DigiLocker — the India Stack",
            "Cost savings in direct benefit transfers (DBT)",
            "Privacy and exclusion concerns for marginalised populations",
            "Countries adopting similar models (Philippines, Brazil, etc.)",
            "Data sovereignty and cybersecurity risks",
        ],
        "common_misconceptions": [
            "Digital infrastructure automatically solves financial inclusion",
            "All countries can replicate India's model without adaptation",
        ],
        "pro_arguments": [
            "India processed more digital payments than any other country in 2023",
            "DBT eliminated ghost beneficiaries, saving billions",
        ],
        "con_arguments": [
            "Aadhaar biometric failures exclude the most vulnerable",
            "Centralised databases create large-scale surveillance risks",
        ],
        "scoring_rubric": {
            "content_accuracy": "Quote recent data on UPI transactions or DBT savings",
            "communication": "Use structured arguments; avoid vague patriotic claims",
            "reasoning": "Acknowledge limitations while making a nuanced case",
        },
    },
    {
        "id": "gd_ca_02",
        "title": "Should India focus on manufacturing or services for economic growth?",
        "category": "Current Affairs",
        "difficulty": "Hard",
        "key_talking_points": [
            "China's 'world factory' model vs. India's IT services dominance",
            "Make in India and PLI schemes",
            "Services sector contributes ~54% of India's GDP",
            "Job creation per unit of investment (manufacturing vs. services)",
            "Export competitiveness and global supply chain shifts",
        ],
        "common_misconceptions": [
            "These are mutually exclusive choices",
            "Manufacturing always creates more jobs than services",
        ],
        "pro_arguments": {
            "manufacturing": [
                "Employs low-skilled workers at scale",
                "China-plus-one strategy creates historic opportunity",
            ],
            "services": [
                "Higher value-add per employee",
                "India's existing talent pool and English advantage",
            ],
        },
        "con_arguments": {
            "manufacturing": ["Requires heavy capital and infrastructure investment"],
            "services": ["Narrow employment base; not for all skill levels"],
        },
        "scoring_rubric": {
            "content_accuracy": "Use GDP data and sector statistics",
            "communication": "Structure the debate clearly — pros/cons per side",
            "reasoning": "Advocate for a balanced approach backed by evidence",
        },
    },
    # ── Abstract ─────────────────────────────────────────────────────────────
    {
        "id": "gd_abs_01",
        "title": "A river in flood — discuss",
        "category": "Abstract",
        "difficulty": "Hard",
        "key_talking_points": [
            "Power and unpredictability of nature",
            "Metaphor for unstoppable change or disruption",
            "Disaster preparedness and community response",
            "Ecological benefits of controlled flooding (soil fertility)",
            "Climate change and increasing flood frequency",
        ],
        "common_misconceptions": [
            "Abstract topics have no right answer — they still require structured thinking",
            "Being creative means being irrelevant — stay grounded",
        ],
        "pro_arguments": [
            "Floods as natural processes that sustain ecosystems",
            "Opportunity to discuss resilience and adaptation",
        ],
        "con_arguments": [
            "Human cost of floods is unacceptable with modern engineering",
        ],
        "scoring_rubric": {
            "content_accuracy": "Demonstrate depth of thought across multiple dimensions",
            "communication": "Introduce a unique angle; invite group exploration",
            "reasoning": "Show lateral thinking without losing structure",
        },
    },
    {
        "id": "gd_abs_02",
        "title": "If silence were a currency, who would be the richest?",
        "category": "Abstract",
        "difficulty": "Hard",
        "key_talking_points": [
            "Value of listening over speaking",
            "Mindfulness and mental health in a noisy world",
            "Power of strategic silence in negotiations",
            "Information asymmetry — those who listen gather more",
        ],
        "common_misconceptions": [
            "Abstract topics are purely philosophical — connect them to the real world",
        ],
        "pro_arguments": [
            "Silent observers often have the most accurate understanding",
            "Leaders who listen well build stronger teams",
        ],
        "con_arguments": [
            "In competitive environments, silence can mean lost opportunity",
        ],
        "scoring_rubric": {
            "content_accuracy": "Show breadth of interpretation",
            "communication": "Be concise — silence is the theme, so don't over-talk",
            "reasoning": "Tie abstract idea to practical placement-relevant insight",
        },
    },
    # ── Social Issues ─────────────────────────────────────────────────────────
    {
        "id": "gd_soc_01",
        "title": "Should college education in India be free for all?",
        "category": "Social Issues",
        "difficulty": "Medium",
        "key_talking_points": [
            "Constitutional right to education (up to age 14)",
            "Brain drain if education is subsidised but graduates emigrate",
            "Quality vs. access trade-off",
            "Nordic model vs. US model comparison",
            "Income-linked repayment schemes as a middle ground",
        ],
        "common_misconceptions": [
            "Free education means low-quality education automatically",
            "Only the poor benefit from free higher education",
        ],
        "pro_arguments": [
            "Reduces socioeconomic inequality and increases social mobility",
            "Educated workforce benefits the entire economy",
        ],
        "con_arguments": [
            "Huge fiscal burden on the government",
            "May reduce incentive for institutions to improve quality",
        ],
        "scoring_rubric": {
            "content_accuracy": "Reference GER (Gross Enrolment Ratio) and NEP 2020",
            "communication": "Engage quieter group members in the discussion",
            "reasoning": "Propose a nuanced solution — not binary yes/no",
        },
    },
    {
        "id": "gd_soc_02",
        "title": "Work from home is more productive than working from office",
        "category": "Social Issues",
        "difficulty": "Easy",
        "key_talking_points": [
            "Stanford study: 13% productivity gain in WFH employees",
            "Collaboration, mentorship, and culture suffer remotely",
            "Hybrid model as the emerging consensus",
            "Infrastructure inequity — not all workers have good home setups",
            "Mental health: isolation vs. commute stress",
        ],
        "common_misconceptions": [
            "Productivity can be measured the same way for all roles",
            "WFH is only relevant to tech workers",
        ],
        "pro_arguments": [
            "Eliminates commute stress and saves 1–2 hours daily",
            "Access to global talent pool without relocation",
        ],
        "con_arguments": [
            "Spontaneous collaboration and serendipitous ideation suffer",
            "Junior employees lose mentorship opportunities",
        ],
        "scoring_rubric": {
            "content_accuracy": "Cite productivity research; distinguish knowledge vs. manual work",
            "communication": "Make structured opening statement",
            "reasoning": "Move beyond personal experience to data-driven argument",
        },
    },
]

CATEGORIES = sorted({t["category"] for t in GD_TOPICS})
DIFFICULTIES = ["Easy", "Medium", "Hard"]


# ---------------------------------------------------------------------------
# Public API functions
# ---------------------------------------------------------------------------

def get_random_gd_topic(
    category: Optional[str] = None,
    difficulty: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns a randomly selected GD topic, optionally filtered by category/difficulty.
    """
    pool = GD_TOPICS.copy()
    if category:
        pool = [t for t in pool if t["category"].lower() == category.lower()]
    if difficulty:
        pool = [t for t in pool if t["difficulty"].lower() == difficulty.lower()]

    if not pool:
        return {
            "success": False,
            "error": f"No topics found for category='{category}' difficulty='{difficulty}'.",
            "available_categories": CATEGORIES,
            "available_difficulties": DIFFICULTIES,
        }

    chosen = random.choice(pool)
    return {
        "success": True,
        "topic": chosen,
        "preparation_time_minutes": 2,
        "discussion_time_minutes": 10,
        "tip": "Identify 2–3 strong talking points before the discussion starts.",
    }


def list_gd_topics(category: Optional[str] = None) -> Dict[str, Any]:
    """
    Returns all topics (optionally filtered by category) with metadata only.
    """
    pool = GD_TOPICS.copy()
    if category:
        pool = [t for t in pool if t["category"].lower() == category.lower()]

    summaries = [
        {
            "id": t["id"],
            "title": t["title"],
            "category": t["category"],
            "difficulty": t["difficulty"],
        }
        for t in pool
    ]
    return {
        "success": True,
        "topics": summaries,
        "total": len(summaries),
        "available_categories": CATEGORIES,
    }


def get_gd_topic_by_id(topic_id: str) -> Dict[str, Any]:
    """Returns the full detail of a specific GD topic by its ID."""
    for t in GD_TOPICS:
        if t["id"] == topic_id:
            return {"success": True, "topic": t}
    return {"success": False, "error": f"Topic '{topic_id}' not found."}
