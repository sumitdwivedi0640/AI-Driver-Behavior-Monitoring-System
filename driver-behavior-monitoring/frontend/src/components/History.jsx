import React, { useEffect, useState } from "react";

export default function History({ apiBase }) {
  const [items, setItems] = useState([]);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const res = await fetch(`${apiBase}/api/incidents?limit=50`);
        const data = await res.json();
        if (!cancelled && Array.isArray(data.items)) setItems(data.items);
      } catch (e) {
        // ignore network errors
      }
    }

    load();
    const t = setInterval(load, 8000);
    return () => {
      cancelled = true;
      clearInterval(t);
    };
  }, [apiBase]);

  return (
    <div className="panel">
      <div className="panel-inner">
      <div style={{ fontWeight: 700, marginBottom: 8 }}>Incident History</div>
      <div style={{ maxHeight: 300, overflow: "auto" }}>
        {items.length === 0 ? (
          <div className="muted">No incidents logged yet.</div>
        ) : (
          items.slice(0, 20).map((it) => (
            <div key={it.id} style={{ marginBottom: 10, paddingBottom: 10, borderBottom: "1px solid #eee" }}>
              <div style={{ fontWeight: 700 }}>{it.event_type}</div>
              <div style={{ fontSize: 12, marginTop: 2 }} className="muted">
                {it.created_at ? new Date(it.created_at).toLocaleString() : ""}{" "}
                {typeof it.track_id === "number" ? `| Track ${it.track_id}` : ""}
              </div>
              <div style={{ fontSize: 12, marginTop: 4 }}>
                Severity: {it.severity} | Safety Score: {it.safety_score}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
    </div>
  );
}

