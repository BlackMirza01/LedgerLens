import { useEffect, useState } from "react";
import { api } from "../api";

export default function Review() {
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({});
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  async function load() {
    const data = await api("/api/review-queue");
    setItems(data);
    if (selected) {
      const fresh = data.find((d) => d.id === selected.id);
      setSelected(fresh || null);
    }
  }

  useEffect(() => {
    load().catch((e) => setErr(e.message));
  }, []);

  function open(doc) {
    setSelected(doc);
    setMsg("");
    const inv = doc.invoice || {};
    setForm({
      supplier_name: inv.supplier_name || "",
      supplier_vat: inv.supplier_vat || "",
      invoice_number: inv.invoice_number || "",
      invoice_date: inv.invoice_date || "",
      currency: inv.currency || "EUR",
      net_amount: inv.net_amount ?? 0,
      vat_amount: inv.vat_amount ?? 0,
      total_amount: inv.total_amount ?? 0,
      notes: inv.notes || "",
      category_id: inv.category_id ?? "",
    });
  }

  function setField(key, value) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  async function save() {
    setErr("");
    setMsg("");
    try {
      const payload = {
        ...form,
        net_amount: Number(form.net_amount),
        vat_amount: Number(form.vat_amount),
        total_amount: Number(form.total_amount),
        category_id: form.category_id === "" ? null : Number(form.category_id),
        invoice_date: form.invoice_date || null,
      };
      const updated = await api(`/api/documents/${selected.id}/invoice`, {
        method: "PATCH",
        json: payload,
      });
      setMsg(`Saved — now ${updated.status}`);
      await load();
      if (updated.status !== "needs_review") setSelected(null);
      else open(updated);
    } catch (e) {
      setErr(e.message);
    }
  }

  return (
    <div className="grid-2">
      <section className="panel">
        <h1>Review queue</h1>
        <p className="lede">Low confidence or broken totals land here. Tweak the fields and re-check.</p>
        {err && <p className="err">{err}</p>}
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>Conf.</th>
              <th>Issues</th>
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.id} style={{ cursor: "pointer" }} onClick={() => open(d)}>
                <td>{d.original_filename}</td>
                <td>{d.confidence != null ? d.confidence.toFixed(2) : "—"}</td>
                <td>{d.validation_issues?.length || 0}</td>
              </tr>
            ))}
            {!items.length && (
              <tr>
                <td colSpan={3} className="muted">
                  Queue is empty. Nice.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      <section className="panel">
        <h2>{selected ? selected.original_filename : "Pick a document"}</h2>
        {!selected && <p className="muted">Select a row to edit extracted fields.</p>}
        {selected && (
          <>
            {selected.validation_issues?.length > 0 && (
              <ul className="issues">
                {selected.validation_issues.map((i) => (
                  <li key={i.id}>
                    [{i.severity}] {i.message}
                  </li>
                ))}
              </ul>
            )}
            {[
              ["supplier_name", "Supplier"],
              ["supplier_vat", "Supplier VAT"],
              ["invoice_number", "Number"],
              ["invoice_date", "Date"],
              ["currency", "Currency"],
              ["net_amount", "Net"],
              ["vat_amount", "VAT"],
              ["total_amount", "Total"],
            ].map(([key, label]) => (
              <div className="field" key={key}>
                <label htmlFor={key}>{label}</label>
                <input
                  id={key}
                  value={form[key]}
                  onChange={(e) => setField(key, e.target.value)}
                  type={key.includes("amount") ? "number" : key === "invoice_date" ? "date" : "text"}
                  step="0.01"
                />
              </div>
            ))}
            <div className="field">
              <label htmlFor="notes">Notes</label>
              <textarea
                id="notes"
                rows={2}
                value={form.notes}
                onChange={(e) => setField("notes", e.target.value)}
              />
            </div>
            {msg && <p className="muted">{msg}</p>}
            <div className="row-actions">
              <button className="btn" type="button" onClick={save}>
                Save & revalidate
              </button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
