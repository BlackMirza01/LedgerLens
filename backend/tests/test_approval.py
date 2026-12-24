from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_amount_over_1000_needs_approval(client, auth_header, approver_header):
    path = FIXTURES / "invoice_energia_big.txt"
    with path.open("rb") as f:
        r = client.post(
            "/api/documents/upload?sync=true",
            headers=auth_header,
            files={"file": ("invoice_energia_big.txt", f, "text/plain")},
        )
    assert r.status_code == 200, r.text
    body = r.json()
    # might land in needs_review if confidence low — force through if so
    if body["status"] == "needs_review":
        inv = body["invoice"]
        net = inv["net_amount"]
        vat = inv["vat_amount"]
        total = round(net + vat, 2)
        # keep total high
        if total <= 1000:
            total = 1540.0
            net = round(total / 1.22, 2)
            vat = round(total - net, 2)
        patch = client.patch(
            f"/api/documents/{body['id']}/invoice",
            headers=auth_header,
            json={
                "net_amount": net,
                "vat_amount": vat,
                "total_amount": total,
                "invoice_number": inv["invoice_number"] or "EN-991",
                "currency": "EUR",
                "supplier_name": inv["supplier_name"] or "Energia Locale SpA",
                "supplier_vat": inv["supplier_vat"] or "IT05544332211",
            },
        )
        assert patch.status_code == 200, patch.text
        body = patch.json()

    assert body["invoice"]["total_amount"] > 1000
    assert body["status"] == "pending_approval"
    assert body["invoice"]["needs_approval"] is True

    # bookkeeper cannot approve
    denied = client.post(f"/api/documents/{body['id']}/approve", headers=auth_header)
    assert denied.status_code == 403

    ok = client.post(f"/api/documents/{body['id']}/approve", headers=approver_header)
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "approved"
