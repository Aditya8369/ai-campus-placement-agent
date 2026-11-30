"""
Public Contributor Roster Page (#955).

Renders the contributor list held in CONTRIBUTORS.md, ordered as written in
that file, so the repository roster and the website show the same names.
"""

from flask import Blueprint, render_template

from utils.contributors import load_contributors

contributors_bp = Blueprint("contributors", __name__)


@contributors_bp.route("/contributors")
def contributors_page():
    """Display every listed contributor with their GitHub profile link."""
    roster = load_contributors()
    return render_template("contributors.html", contributors=roster, total=len(roster))
