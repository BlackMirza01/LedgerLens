def test_xml_with_external_entity_does_not_leak_files(tmp_path):
    from app.extractors.fatturapa import parse_fatturapa

    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-VALUE")
    xml = tmp_path / "evil.xml"
    xml.write_text(
        '<?xml version="1.0"?>'
        f'<!DOCTYPE r [<!ENTITY x SYSTEM "file://{secret}">]>'
        "<p:FatturaElettronica xmlns:p=\"http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2\">&x;</p:FatturaElettronica>"
    )
    try:
        result = parse_fatturapa(xml)
    except Exception:  # a parse error is an acceptable outcome
        return
    assert "TOP-SECRET-VALUE" not in repr(result)
