from app.models import Document, User


def _approve(client, approver_header, doc_id):
    r = client.post(f"/api/documents/{doc_id}/approve", headers=approver_header)
    assert r.status_code == 200, r.text


def test_approved_invoice_cannot_be_edited(client, auth_header, approver_header, make_pending_doc):
    doc = make_pending_doc(auth_header)
    _approve(client, approver_header, doc["id"])

    r = client.patch(
        f"/api/documents/{doc['id']}/invoice",
        headers=auth_header,
        json={"total_amount": 10.0},
    )
    assert r.status_code == 409


def test_approved_invoice_cannot_be_rejected(client, auth_header, approver_header, make_pending_doc):
    doc = make_pending_doc(auth_header)
    _approve(client, approver_header, doc["id"])

    r = client.post(f"/api/documents/{doc['id']}/reject", headers=approver_header)
    assert r.status_code == 409


def test_approved_document_cannot_be_reprocessed(client, auth_header, approver_header, make_pending_doc):
    doc = make_pending_doc(auth_header)
    _approve(client, approver_header, doc["id"])

    r = client.post(f"/api/documents/{doc['id']}/reprocess", headers=auth_header)
    assert r.status_code == 409


def test_approver_cannot_change_amounts(client, auth_header, approver_header, make_pending_doc):
    doc = make_pending_doc(auth_header)
    r = client.patch(
        f"/api/documents/{doc['id']}/invoice",
        headers=approver_header,
        json={"total_amount": 10.0},
    )
    assert r.status_code == 403


def test_uploader_cannot_approve_their_own_document(
    client, db_session, auth_header, approver_header, make_pending_doc
):
    doc = make_pending_doc(auth_header)
    approver = db_session.query(User).filter_by(email="approver@bottega.local").one()
    db_session.get(Document, doc["id"]).uploaded_by = approver.id
    db_session.commit()

    r = client.post(f"/api/documents/{doc['id']}/approve", headers=approver_header)
    assert r.status_code == 403
