from utils.citation_formatter import format_citation


def test_format_citation():
    assert "(2025)" in format_citation("A. Turing", "Computing Machinery", "Mind", 2025, style="apa")
    assert '"Computing Machinery,"' in format_citation("A. Turing", "Computing Machinery", "Mind", 2025, style="ieee")
