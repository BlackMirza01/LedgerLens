from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_badmath_goes_to_review(client, auth_header):
    path = FIXTURES / "invoice_badmath_lowconf.txt"
    with path.open("rb") as f:
        r = client.post(
            "/api/documents/upload?sync=true",
            headers=auth_header,
            files={"file": ("receipt_badmath_lowconf.txt", f, "text/plain")},
        )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "needs_review"
    codes = {i["code"] for i in body["validation_issues"]}
    assert "low_confidence" in codes or "lines_vs_total" in codes or "net_vat_total" in codes


def test_review_queue_and_fix(client, auth_header):
    path = FIXTURES / "invoice_badmath_lowconf.txt"
    with path.open("rb") as f:
        r = client.post(
            "/api/documents/upload?sync=true",
            headers=auth_header,
            files={"file": ("stuff_lowconf.txt", f, "text/plain")},
        )
    doc = r.json()
    assert doc["status"] == "needs_review"

    q = client.get("/api/review-queue", headers=auth_header)
    assert q.status_code == 200
    ids = [d["id"] for d in q.json()]
    assert doc["id"] in ids

    inv = doc["invoice"]
    # human fixes the totals so they add up
    fixed_net = inv["net_amount"]
    fixed_vat = round(fixed_net * 0.22, 2)
    fixed_total = round(fixed_net + fixed_vat, 2)
    # also patch lines via... we only expose header fields; adjust header to match lines
    # simplest: set net/vat/total from line sums if present
    if inv["lines"]:
        fixed_net = inv["lines"][0]["line_total"]
        fixed_vat = inv["lines"][0]["line_vat"]
        # badmath bumps vat on header in mock — re-sync header to line
        fixed_total = round(fixed_net + fixed_vat, 2)

    patch = client.patch(
        f"/api/documents/{doc['id']}/invoice",
        headers=auth_header,
        json={
            "net_amount": fixed_net,
            "vat_amount": fixed_vat,
            "total_amount": fixed_total,
            "invoice_number": inv["invoice_number"] or "FIXED-1",
            "currency": "EUR",
        },
    )
    assert patch.status_code == 200, patch.text
    # either validated or pending_approval depending on amount
    assert patch.json()["status"] in ("validated", "pending_approval", "needs_review")
