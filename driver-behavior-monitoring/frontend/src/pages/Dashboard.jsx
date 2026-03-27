import React, { useCallback, useMemo, useRef, useState } from "react";
import VideoFeed from "../components/VideoFeed.jsx";
import AlertPanel from "../components/AlertPanel.jsx";
import ScoreCard from "../components/ScoreCard.jsx";
import History from "../components/History.jsx";

function mergeAlerts(prev, incoming) {
  const byId = new Map();
  for (const a of prev) byId.set(a.incident_id, a);
  for (const a of incoming) byId.set(a.incident_id, a);
  return Array.from(byId.values()).sort((a, b) => (b.created_at ?? 0) - (a.created_at ?? 0)).slice(0, 30);
}

export default function Dashboard() {
  const wsUrl = import.meta.env.VITE_WS_URL
    ? import.meta.env.VITE_WS_URL
    : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/detect`;
  const apiBase = import.meta.env.VITE_API_BASE ? import.meta.env.VITE_API_BASE : window.location.origin;

  const [driverScore, setDriverScore] = useState(100);
  const [fatigueScore, setFatigueScore] = useState(0);
  const [scoreBreakdown, setScoreBreakdown] = useState({});
  const [tracks, setTracks] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [wsStatus, setWsStatus] = useState("connecting");
  const lastPhoneLocalAlertTsRef = useRef(0);

  const addLocalAlert = useCallback((eventType, message) => {
    const nowSec = Date.now() / 1000;
    setAlerts((prev) =>
      mergeAlerts(prev, [
        {
          incident_id: `local-${eventType}-${Math.floor(nowSec)}`,
          created_at: nowSec,
          event_type: eventType,
          severity: "unsafe",
          message,
          track_id: null,
        },
      ]),
    );
  }, []);

  const onPayload = useCallback((payload) => {
    if (!payload) return;
    if (typeof payload.driver_score === "number") setDriverScore(payload.driver_score);
    if (typeof payload.fatigue_score === "number") setFatigueScore(payload.fatigue_score);
    if (payload.score_breakdown && typeof payload.score_breakdown === "object") {
      setScoreBreakdown(payload.score_breakdown);
    }
    if (Array.isArray(payload.tracks)) setTracks(payload.tracks);
    if (Array.isArray(payload.alerts) && payload.alerts.length > 0) {
      setAlerts((prev) => mergeAlerts(prev, payload.alerts));
    }

    // Frontend fallback: immediate phone warning from live boxes (helps UX
    // when backend incident threshold is not reached yet).
    if (Array.isArray(payload.boxes)) {
      const hasPhone = payload.boxes.some((b) => String(b.label || "").toLowerCase().includes("phone"));
      const nowMs = Date.now();
      if (hasPhone && nowMs - lastPhoneLocalAlertTsRef.current > 3000) {
        addLocalAlert("PHONE_DETECTED_FRONTEND", "Phone detected!");
        lastPhoneLocalAlertTsRef.current = nowMs;
      }
    }
  }, [addLocalAlert]);

  return (
    <div className="app-shell">
      <div className="title-row">
        <h2 style={{ margin: 0 }}>Driver Behavior Monitoring</h2>
        <div className="chip">WebSocket: {wsStatus}</div>
      </div>

      <div className="grid">
        <div>
          <div className="panel">
            <div className="panel-inner">
              <VideoFeed wsUrl={wsUrl} onPayload={onPayload} onStatusChange={setWsStatus} />
            </div>
          </div>
        </div>

        <div>
          <ScoreCard driverScore={driverScore} fatigueScore={fatigueScore} scoreBreakdown={scoreBreakdown} tracks={tracks} />
          <div style={{ height: 12 }} />
          <AlertPanel alerts={alerts} />
          <div style={{ height: 12 }} />
          <History apiBase={apiBase} />
        </div>
      </div>
    </div>
  );
}

