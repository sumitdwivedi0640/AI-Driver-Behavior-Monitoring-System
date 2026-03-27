import React, { useMemo } from "react";

function scoreColor(score) {
  if (score >= 80) return "#44cc88";
  if (score >= 50) return "#ffcc00";
  return "#ff3300";
}

export default function ScoreCard({ driverScore, tracks }) {
  const worstTrack = useMemo(() => {
    if (!Array.isArray(tracks) || tracks.length === 0) return null;
    return tracks.reduce((acc, t) => (!acc ? t : (t.safety_score ?? 100) < (acc.safety_score ?? 100) ? t : acc), null);
  }, [tracks]);

  const color = scoreColor(driverScore);

  return (
    <div style={{ border: "1px solid #ddd", borderRadius: 8, padding: 12 }}>
      <div style={{ fontWeight: 700, marginBottom: 4 }}>Driver Safety Score</div>
      <div style={{ fontSize: 44, fontWeight: 800, color, lineHeight: "52px" }}>{driverScore}</div>
      <div style={{ color: "#666", fontSize: 12 }}>
        {worstTrack ? (
          <>
            Worst Track: {worstTrack.track_id} | Drowsy: {worstTrack.drowsy ? "Yes" : "No"} | Yawn:{" "}
            {worstTrack.yawn ? "Yes" : "No"} | Distraction: {worstTrack.distraction ? "Yes" : "No"} | Phone:{" "}
            {worstTrack.phone_active ? "Yes" : "No"}
          </>
        ) : (
          "Waiting for detections..."
        )}
      </div>
    </div>
  );
}

