"""Tests for the contributor roster parser and the public /contributors page (#955)."""

import re

from utils.contributors import DEFAULT_ROSTER_PATH, load_contributors

ENTRY_PATTERN = re.compile(r"^- \[[^\]]+\]\(https://github\.com/[^/?#]+")


def test_parses_real_entries_and_skips_fenced_template(tmp_path):
    roster = tmp_path / "CONTRIBUTORS.md"
    roster.write_text(
        "# Contributors\n\n"
        "- [Alice Doe](https://github.com/alicedoe) - 12 merged pull requests\n"
        "- [Bob Ray](https://github.com/bobray/)\n\n"
        "```markdown\n"
        "- [Contributor Name](https://github.com/your-github-username) - What you contributed\n"
        "```\n",
        encoding="utf-8",
    )

    people = load_contributors(str(roster))

    assert [p["name"] for p in people] == ["Alice Doe", "Bob Ray"]
    assert people[0]["username"] == "alicedoe"
    assert people[0]["role"] == "12 merged pull requests"
    assert people[1]["username"] == "bobray"
    assert people[1]["role"] == ""


def test_preserves_file_order_and_dedupes_profiles(tmp_path):
    roster = tmp_path / "CONTRIBUTORS.md"
    roster.write_text(
        "- [Zeta](https://github.com/zeta) - last name first\n"
        "- [Alpha](https://github.com/alpha) - early name\n"
        "- [Zeta Again](https://github.com/zeta) - duplicate profile\n",
        encoding="utf-8",
    )

    assert [p["username"] for p in load_contributors(str(roster))] == ["zeta", "alpha"]


def test_shipped_roster_is_the_page_source():
    people = load_contributors()

    assert len(people) >= 2
    assert people[0]["username"] == "deepikagandla74"
    assert len({p["profile"] for p in people}) == len(people)
    assert all(ENTRY_PATTERN.match(f"- [{p['name']}]({p['profile']})") for p in people)


def test_contributors_page_is_public_and_lists_every_entry(client):
    people = load_contributors()

    response = client.get("/contributors")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    for person in people:
        assert person["name"] in html
        assert person["profile"] in html
    assert f'{len(people)} people have contributed' in html


def test_default_roster_path_is_repository_file():
    assert DEFAULT_ROSTER_PATH.replace("\\", "/").endswith("/CONTRIBUTORS.md")
