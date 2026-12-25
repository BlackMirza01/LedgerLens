def test_oversized_upload_is_rejected(client, auth_header, monkeypatch):
    from app import config as cfg

    monkeypatch.setattr(cfg.settings, "max_upload_bytes", 100)
    r = client.post(
        "/api/documents/upload",
        headers=auth_header,
        files={"file": ("big.txt", b"x" * 500, "text/plain")},
    )
    assert r.status_code == 413


def test_unsupported_extension_is_rejected(client, auth_header):
    r = client.post(
        "/api/documents/upload",
        headers=auth_header,
        files={"file": ("payload.exe", b"MZ", "application/octet-stream")},
    )
    assert r.status_code == 400
