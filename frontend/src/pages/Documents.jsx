import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { API, api, getToken } from "../api";

function money(n) {
  if (n == null) return "—";
  return Number(n).toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export default function Documents() {
  const [docs, setDocs] = useState([]);
  const [err, setErr] = useState("");
  const [drag, setDrag] = useState(false);
  const [uploading, setUploading] = useState(false);

  const load = useCallback(() => {
    api("/api/documents")
      .then(setDocs)
      .catch((e) => setErr(e.message));
  }, []);

  useEffect(() => {
    load();
    const t = setInterval(load, 4000); // poll while pipeline threads finish
    return () => clearInterval(t);
  }, [load]);

  async function uploadFiles(files) {
    setUploading(true);
    setErr("");
    try {
      for (const file of files) {
        const fd = new FormData();
        fd.append("file", file);
        const res = await fetch(`${API}/api/documents/upload`, {
          method: "POST",
          headers: { Authorization: `Bearer ${getToken()}` },
          body: fd,
        });
        if (!res.ok) {
          const body = await res.json().catch(() => ({}));
          throw new Error(body.detail || res.statusText);
        }
      }
      load();
    } catch (e) {
      setErr(e.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <section className="panel">
        <h1>Documents</h1>
        <p className="lede">
          Drop PDF, JPG, PNG or FatturaPA XML. XML parses for real; everything else gets the mock
          extractor.
        </p>
        <div
          className={`drop ${drag ? "drag" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDrag(false);
            uploadFiles([...e.dataTransfer.files]);
          }}
        >
          <p>{uploading ? "Uploading…" : "Drag files here, or pick from disk"}</p>
          <label className="btn secondary" style={{ display: "inline-block", marginTop: "0.75rem" }}>
            Choose files
            <input
              type="file"
              multiple
              accept=".pdf,.jpg,.jpeg,.png,.xml,.txt"
              hidden
              onChange={(e) => uploadFiles([...e.target.files])}
            />
          </label>
        </div>
        {err && <p className="err">{err}</p>}
      </section>

      <section className="panel">
        <h2>Recent</h2>
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>Status</th>
              <th>Supplier</th>
              <th>Number</th>
              <th>Total</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id}>
                <td>{d.original_filename}</td>
                <td>
                  <span className={`badge ${d.status}`}>{d.status}</span>
                </td>
                <td>{d.invoice?.supplier_name || "—"}</td>
                <td>{d.invoice?.invoice_number || "—"}</td>
                <td>{money(d.invoice?.total_amount)}</td>
                <td>
                  {d.status === "needs_review" && (
                    <Link to="/review">Fix →</Link>
                  )}
                </td>
              </tr>
            ))}
            {!docs.length && (
              <tr>
                <td colSpan={6} className="muted">
                  Nothing uploaded yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>
    </>
  );
}
