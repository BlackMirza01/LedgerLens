import { useEffect, useState } from "react";
import { API, api, getToken } from "../api";

function money(n) {
  return Number(n || 0).toLocaleString("it-IT", { style: "currency", currency: "EUR" });
}

export default function Reports() {
  const [byMonth, setByMonth] = useState([]);
  const [byCat, setByCat] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([api("/api/reports/spend-by-month"), api("/api/reports/spend-by-category")])
      .then(([m, c]) => {
        setByMonth(m);
        setByCat(c);
      })
      .catch((e) => setErr(e.message));
  }, []);

  const monthTotal = byMonth.reduce((s, r) => s + r.total, 0);

  return (
    <>
      <section className="panel">
        <h1>Spend reports</h1>
        <p className="lede">Validated / approved invoices only. CSV dumps everything.</p>
        {err && <p className="err">{err}</p>}
        <div className="stat-row">
          <div className="stat">
            <strong>{money(monthTotal)}</strong>
            <span>Total in reports</span>
          </div>
          <div className="stat">
            <strong>{byMonth.reduce((s, r) => s + r.count, 0)}</strong>
            <span>Invoices</span>
          </div>
          <div className="stat">
            <strong>{byCat.length}</strong>
            <span>Categories</span>
          </div>
        </div>
        <a
          className="btn secondary"
          href={`${API}/api/reports/export.csv`}
          onClick={(e) => {
            e.preventDefault();
            fetch(`${API}/api/reports/export.csv`, {
              headers: { Authorization: `Bearer ${getToken()}` },
            })
              .then((r) => r.blob())
              .then((blob) => {
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "ledgerlens-export.csv";
                a.click();
                URL.revokeObjectURL(url);
              });
          }}
        >
          Download CSV
        </a>
      </section>

      <div className="grid-2">
        <section className="panel">
          <h2>By month</h2>
          <table>
            <thead>
              <tr>
                <th>Period</th>
                <th>Count</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {byMonth.map((r) => (
                <tr key={`${r.year}-${r.month}`}>
                  <td>
                    {r.year}-{String(r.month).padStart(2, "0")}
                  </td>
                  <td>{r.count}</td>
                  <td>{money(r.total)}</td>
                </tr>
              ))}
              {!byMonth.length && (
                <tr>
                  <td colSpan={3} className="muted">
                    No spend yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>

        <section className="panel">
          <h2>By category</h2>
          <table>
            <thead>
              <tr>
                <th>Category</th>
                <th>Count</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {byCat.map((r) => (
                <tr key={r.category_id ?? "none"}>
                  <td>{r.category_name}</td>
                  <td>{r.count}</td>
                  <td>{money(r.total)}</td>
                </tr>
              ))}
              {!byCat.length && (
                <tr>
                  <td colSpan={3} className="muted">
                    No spend yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>
    </>
  );
}
