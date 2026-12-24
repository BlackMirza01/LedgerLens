from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _upload(client, headers, path: Path, name: str | None = None):
    with path.open("rb") as f:
        r = client.post(
            "/api/documents/upload?sync=true",
            headers=headers,
            files={"file": (name or path.name, f, "application/xml")},
        )
    assert r.status_code == 200, r.text
    return r.json()


def test_hash_duplicate(client, auth_header):
    a = _upload(client, auth_header, FIXTURES / "fattura_hosting.xml")
    assert a["status"] != "duplicate"
    b = _upload(client, auth_header, FIXTURES / "fattura_hosting.xml")
    assert b["status"] == "duplicate"
    assert b["duplicate_of_id"] == a["id"]


def test_identity_duplicate_different_file(client, auth_header, tmp_path):
    # same XML content fields, different bytes → identity dupe, not hash
    src = (FIXTURES / "fattura_ufficio.xml").read_text(encoding="utf-8")
    first = tmp_path / "a.xml"
    second = tmp_path / "b.xml"
    first.write_text(src, encoding="utf-8")
    # tweak a comment-ish whitespace so hash differs but parsed fields match
    second.write_text(src + "\n<!-- copy -->\n", encoding="utf-8")

    a = _upload(client, auth_header, first, "a.xml")
    assert a["status"] in ("validated", "pending_approval")
    b = _upload(client, auth_header, second, "b.xml")
    assert b["status"] == "duplicate"
    assert b["duplicate_of_id"] == a["id"]
    assert "FT-2024-0042" in (b.get("error_message") or "")
