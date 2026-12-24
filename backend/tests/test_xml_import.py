from pathlib import Path

from app.extractors.fatturapa import parse_fatturapa

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_parse_fattura_ufficio_fields():
    ext = parse_fatturapa(FIXTURES / "fattura_ufficio.xml")
    assert ext.source_kind == "fatturapa"
    assert ext.confidence == 1.0
    assert ext.supplier_name == "Forniture Ufficio Rossi Srl"
    assert ext.supplier_vat == "IT01555666777"
    assert ext.customer_name == "Bottega Demo srl"
    assert ext.invoice_number == "FT-2024-0042"
    assert str(ext.invoice_date) == "2024-03-15"
    assert ext.currency == "EUR"
    assert ext.net_amount == 200.0
    assert ext.vat_amount == 44.0
    assert ext.total_amount == 244.0
    assert len(ext.lines) == 2
    assert ext.lines[0].description.startswith("Risma")
    assert ext.lines[1].line_total == 160.0


def test_parse_fattura_hosting_default_ns():
    ext = parse_fatturapa(FIXTURES / "fattura_hosting.xml")
    assert ext.supplier_vat == "IT09887766554"
    assert ext.invoice_number == "CH-8891"
    assert ext.total_amount == 146.40
    assert len(ext.lines) == 1


def test_xml_upload_skips_review(client, auth_header):
    path = FIXTURES / "fattura_ufficio.xml"
    with path.open("rb") as f:
        r = client.post(
            "/api/documents/upload?sync=true",
            headers=auth_header,
            files={"file": ("fattura_ufficio.xml", f, "application/xml")},
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] in ("validated", "pending_approval")
    assert body["source_kind"] == "fatturapa"
    assert body["invoice"]["invoice_number"] == "FT-2024-0042"
    assert body["invoice"]["category_id"] is not None  # supplier rule hit
