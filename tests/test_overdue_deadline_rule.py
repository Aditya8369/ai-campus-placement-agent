"""
Regression tests for overdue application deadlines (#947)
=========================================================
`rule_urgent_application_deadline()` clamped a negative days-remaining to 0 and had no
overdue branch, so a deadline 40 days in the past was rendered as "Due Today", and the
`ORDER BY deadline_date ASC` + `break` let that stale row permanently crowd out the
application that was actually coming up.
"""

import datetime as dt

import pytest

import config
from utils.database import init_db, save_job_application
from utils.next_action_rules import (
    load_student_candidate_state,
    rule_urgent_application_deadline,
)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = str(tmp_path / "test_overdue_deadline.db")
    monkeypatch.setattr(config, "DATABASE_PATH", test_db)
    monkeypatch.setattr(config, "BASE_DIR", str(tmp_path))
    init_db()
    return test_db


def add_application(app_id, company, student_id, offset_days, status="Interview"):
    deadline = (dt.date.today() + dt.timedelta(days=offset_days)).isoformat()
    save_job_application(
        app_id=app_id,
        student_id=student_id,
        company_name=company,
        role_title="Software Engineer",
        status=status,
        application_date="2026-01-01",
        deadline_date=deadline,
    )


# ---------------------------------------------------------------- rule copy

def test_negative_days_render_as_overdue():
    from utils.next_action_rules import CandidateState

    action = rule_urgent_application_deadline(CandidateState(
        student_id="s1",
        has_urgent_deadline=True,
        urgent_application_company="OldCorp",
        urgent_application_role="Software Engineer",
        urgent_days_remaining=-40,
    ))

    assert action is not None
    assert action.badge == "Overdue"
    assert action.title == "Overdue Application Deadline: OldCorp"
    assert "was due 40 days ago!" in action.description
    assert "is due today" not in action.description


def test_single_day_overdue_is_not_pluralised():
    from utils.next_action_rules import CandidateState

    action = rule_urgent_application_deadline(CandidateState(
        student_id="s1",
        has_urgent_deadline=True,
        urgent_application_company="OldCorp",
        urgent_days_remaining=-1,
    ))

    assert action.badge == "Overdue"
    assert "was due 1 day ago!" in action.description


def test_zero_days_still_reads_due_today():
    from utils.next_action_rules import CandidateState

    action = rule_urgent_application_deadline(CandidateState(
        student_id="s1",
        has_urgent_deadline=True,
        urgent_application_company="TodayCorp",
        urgent_days_remaining=0,
    ))

    assert action.badge == "Due Today"
    assert action.title == "Upcoming Application Deadline: TodayCorp"
    assert "is due today!" in action.description


# ------------------------------------------------------------- loader state

def test_loader_keeps_the_sign_of_an_overdue_deadline():
    add_application("app_old", "OldCorp", "dana", -40)

    state = load_student_candidate_state("dana")

    assert state.has_urgent_deadline is True
    assert state.urgent_application_company == "OldCorp"
    assert state.urgent_days_remaining == -40

    card = rule_urgent_application_deadline(state).to_dict()
    assert card["badge"] == "Overdue"
    assert card["title"] == "Overdue Application Deadline: OldCorp"


def test_upcoming_deadline_wins_over_a_stale_one():
    add_application("app_old", "OldCorp", "dana", -40)
    add_application("app_new", "TomorrowCorp", "dana", 1)

    state = load_student_candidate_state("dana")

    assert state.urgent_application_company == "TomorrowCorp"
    assert state.urgent_days_remaining == 1

    card = rule_urgent_application_deadline(state).to_dict()
    assert card["badge"] == "Due Tomorrow"
    assert "TomorrowCorp" in card["title"]
    assert "OldCorp" not in card["title"]


def test_closed_applications_do_not_occupy_the_card():
    # "Selected" is a real APPLICATION_STAGES value, unlike the previously listed
    # "offer_accepted" / "withdrawn", so the deadline for it is already closed.
    add_application("app_done", "SelectedCorp", "dana", -2, status="Selected")

    state = load_student_candidate_state("dana")

    assert state.has_urgent_deadline is False
    assert rule_urgent_application_deadline(state) is None


def test_live_applications_still_reach_the_card():
    for stage in ("Applied", "Assessment", "Interview"):
        add_application(f"app_{stage}", f"{stage}Corp", "dana", 2, status=stage)

    state = load_student_candidate_state("dana")

    assert state.has_urgent_deadline is True
    assert state.urgent_days_remaining == 2
