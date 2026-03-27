import React, { useMemo } from "react";

function scoreColor(score) {
  if (score >= 80) return "#44cc88";
  if (score >= 50) return "#ffcc00";
  return "#ff3300";
}

export default function ScoreCard({ driverScore, fatigueScore, scoreBreakdown, tracks }) {
  const worstTrack = useMemo(() => {
    if (!Array.isArray(tracks) || tracks.length === 0) return null;
    return tracks.reduce((acc, t) => (!acc ? t : (t.safety_score ?? 100) < (acc.safety_score ?? 100) ? t : acc), null);
  }, [tracks]);

  const color = scoreColor(driverScore);
  const fatigueColor = fatigueScore >= 70 ? "#ff3300" : fatigueScore >= 40 ? "#ffcc00" : "#44cc88";
  const flags = scoreBreakdown?.active_flags || {};

  return (
    <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
      <div style={{ fontWeight: 700, marginBottom: 4 }}>Driver Safety Score</div>
      <div style={{ fontSize: 44, fontWeight: 800, color, lineHeight: "52px" }}>{driverScore}</div>
      <div style={{ marginBottom: 8, color: fatigueColor, fontSize: 13, fontWeight: 700 }}>
        Fatigue Score: {fatigueScore}
      </div>
      <div style={{ color: "#666", fontSize: 12 }}>
        {worstTrack ? (
          <>
            Worst Track: {worstTrack.track_id} | Drowsy: {worstTrack.drowsy ? "Yes" : "No"} | Yawn:{" "}
            {worstTrack.yawn ? "Yes" : "No"} | Distraction: {worstTrack.distraction ? "Yes" : "No"} | Phone:{" "}
            {worstTrack.phone_active ? "Yes" : "No"} | Eyes Closed: {worstTrack.eyes_closed ? "Yes" : "No"} | L-EAR:{" "}
            {typeof worstTrack.left_ear === "number" ? worstTrack.left_ear.toFixed(2) : "N/A"} | R-EAR:{" "}
            {typeof worstTrack.right_ear === "number" ? worstTrack.right_ear.toFixed(2) : "N/A"} | Fatigue Alert:{" "}
            {worstTrack.fatigue_alert ? "Yes" : "No"}
          </>
        ) : (
          "Waiting for detections..."
        )}
      </div>
      <div style={{ color: "#666", fontSize: 12, marginTop: 8 }}>
        Active Flags: Drowsy={flags.drowsy ? "1" : "0"}, Yawn={flags.yawn ? "1" : "0"}, Distraction=
        {flags.distraction ? "1" : "0"}, Phone={flags.phone_active ? "1" : "0"}, LSTM={flags.lstm_unsafe ? "1" : "0"},
        Fatigue={flags.fatigue_alert ? "1" : "0"}
      </div>
    </div>
  );
}

