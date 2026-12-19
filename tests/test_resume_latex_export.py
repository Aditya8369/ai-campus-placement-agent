from utils.resume_latex_export import escape_latex, render_resume_latex


def test_render_resume_latex_escapes():
    assert r"\&" in escape_latex("R&D")
    tex = render_resume_latex("Ada Lovelace", "ML & Systems", ["Python", "C++"])
    assert r"\begin{document}" in tex
    assert r"\&" in tex
