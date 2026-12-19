from utils.vcard_import import parse_vcard_contacts


def test_parse_vcard_contacts():
    vcf = "BEGIN:VCARD\nFN:Jane Doe\nEMAIL:jane@example.com\nORG:Acme\nEND:VCARD"
    contacts = parse_vcard_contacts(vcf)
    assert contacts == [{"name": "Jane Doe", "email": "jane@example.com", "organization": "Acme"}]
