import React, { useEffect, useMemo, useRef, useState } from "react";

function severityColor(sev) {
  if (sev === "unsafe") return "#ff3300";
  if (sev === "warning") return "#ffcc00";
  return "#44cc88";
}

function beep(audioCtxRef) {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  if (!audioCtxRef.current) audioCtxRef.current = new AudioCtx();
  const ctx = audioCtxRef.current;
  if (ctx.state === "suspended") {
    ctx.resume().catch(() => {});
  }
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = "square";
  osc.frequency.value = 900;
  gain.gain.value = 0.07;
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start();
  setTimeout(() => {
    osc.stop();
  }, 160);
}

export default function AlertPanel({ alerts }) {
  const [seen, setSeen] = useState(new Set());
  const [soundEnabled, setSoundEnabled] = useState(false);
  const prevCountRef = useRef(0);
  const audioCtxRef = useRef(null);

  const newAlerts = useMemo(() => {
    const s = seen;
    return (alerts || []).filter((a) => a?.incident_id && !s.has(a.incident_id));
  }, [alerts, seen]);

  useEffect(() => {
    const next = new Set(seen);
    let changed = false;

    for (const a of newAlerts) {
      if (a?.incident_id) {
        next.add(a.incident_id);
        changed = true;
      }
    }

    if (changed) {
      setSeen(next);
    }

    if (soundEnabled && newAlerts.length > 0 && prevCountRef.current !== alerts.length) {
      beep(audioCtxRef);
    }
    prevCountRef.current = alerts.length;
  }, [newAlerts, alerts.length, seen, soundEnabled]);

  const enableSound = async () => {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      if (!audioCtxRef.current) audioCtxRef.current = new AudioCtx();
      await audioCtxRef.current.resume();
      setSoundEnabled(true);
      beep(audioCtxRef);
    } catch {
      // ignore
    }
  };

  return (
    <div className="panel">
      <div className="panel-inner">
        <div style={{ fontWeight: 700, marginBottom: 8, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span>Alerts</span>
          <button type="button" className="btn" onClick={enableSound}>
            {soundEnabled ? "Sound Enabled" : "Enable Alert Sound"}
          </button>
        </div>
      <div style={{ maxHeight: 240, overflow: "auto" }}>
        {(alerts || []).length === 0 ? (
          <div className="muted">No unsafe behavior detected.</div>
        ) : (
          (alerts || []).slice(0, 12).map((a) => (
            <div
              key={a.incident_id}
              style={{
                borderLeft: `4px solid ${severityColor(a.severity)}`,
                paddingLeft: 10,
                marginBottom: 10,
              }}
            >
              <div style={{ fontWeight: 700, color: severityColor(a.severity) }}>{a.message || a.event_type}</div>
              <div style={{ fontSize: 12 }} className="muted">
                {a.created_at ? new Date(a.created_at * 1000).toLocaleTimeString() : "Just now"}{" "}
                {typeof a.track_id === "number" ? `| Track ${a.track_id}` : ""}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
    </div>
  );
}

