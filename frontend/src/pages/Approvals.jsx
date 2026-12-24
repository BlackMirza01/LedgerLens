import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";

function money(n) {
  return Number(n || 0).toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export default function Approvals() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [err, setErr] = useState("");

  async function load() {
    const data = await api("/api/approvals");
    setItems(data);
  }

  useEffect(() => {
    load().catch((e) => setErr(e.message));
  }, []);

  async function act(id, kind) {
    setErr("");
    try {
      await api(`/api/documents/${id}/${kind}`, { method: "POST" });
      await load();
    } catch (e) {
      setErr(e.message);
    }
  }

  const canApprove = user.role === "approver" || user.role === "admin";

  return (
    <section className="panel">
      <h1>Approvals</h1>
      <p className="lede">
        Anything over €1,000 waits here. {canApprove ? "You can approve." : "You need the approver role."}
      </p>
      {err && <p className="err">{err}</p>}
      <table>
        <thead>
          <tr>
            <th>Supplier</th>
            <th>Number</th>
            <th>Date</th>
            <th>Total</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {items.map((d) => (
            <tr key={d.id}>
              <td>{d.invoice?.supplier_name}</td>
              <td>{d.invoice?.invoice_number}</td>
              <td>{d.invoice?.invoice_date || "—"}</td>
              <td>{money(d.invoice?.total_amount)}</td>
              <td className="row-actions">
                {canApprove && (
                  <>
                    <button className="btn" type="button" onClick={() => act(d.id, "approve")}>
                      Approve
                    </button>
                    <button
                      className="btn secondary"
                      type="button"
                      onClick={() => act(d.id, "reject")}
                    >
                      Reject
                    </button>
                  </>
                )}
              </td>
            </tr>
          ))}
          {!items.length && (
            <tr>
              <td colSpan={5} className="muted">
                No pending approvals.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </section>
  );
}
