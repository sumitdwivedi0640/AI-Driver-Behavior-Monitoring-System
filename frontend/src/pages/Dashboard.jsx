import React, { useCallback, useMemo, useState } from "react";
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
  const [tracks, setTracks] = useState([]);
  const [alerts, setAlerts] = useState([]);

  const onPayload = useCallback((payload) => {
    if (!payload) return;
    if (typeof payload.driver_score === "number") setDriverScore(payload.driver_score);
    if (Array.isArray(payload.tracks)) setTracks(payload.tracks);
    if (Array.isArray(payload.alerts) && payload.alerts.length > 0) {
      setAlerts((prev) => mergeAlerts(prev, payload.alerts));
    }
  }, []);

  return (
    <div style={{ padding: 16, fontFamily: "Arial, sans-serif" }}>
      <h2 style={{ margin: "0 0 12px 0" }}>Driver Behavior Monitoring</h2>

      <div style={{ display: "grid", gridTemplateColumns: "1.5fr 1fr", gap: 16 }}>
        <div>
          <VideoFeed wsUrl={wsUrl} onPayload={onPayload} />
        </div>

        <div>
          <ScoreCard driverScore={driverScore} tracks={tracks} />
          <div style={{ height: 12 }} />
          <AlertPanel alerts={alerts} />
          <div style={{ height: 12 }} />
          <History apiBase={apiBase} />
        </div>
      </div>
    </div>
  );
}

