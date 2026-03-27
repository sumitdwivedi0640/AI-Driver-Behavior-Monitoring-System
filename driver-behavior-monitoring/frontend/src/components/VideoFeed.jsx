import React, { useEffect, useMemo, useRef, useState } from "react";

export default function VideoFeed({ wsUrl, onPayload, onStatusChange }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const wsRef = useRef(null);

  const [wsStatus, setWsStatus] = useState("connecting");

  const targetFps = useMemo(() => {
    const v = import.meta.env.VITE_TARGET_FPS;
    const n = v ? Number(v) : 10;
    return Number.isFinite(n) && n > 0 ? n : 10;
  }, []);

  const sendingRef = useRef(false);
  const lastBoxesRef = useRef([]);

  const drawOverlay = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(video, 0, 0, w, h);

    const boxes = lastBoxesRef.current || [];
    for (const b of boxes) {
      const x1 = b.x1 * w;
      const y1 = b.y1 * h;
      const x2 = b.x2 * w;
      const y2 = b.y2 * h;
      ctx.strokeStyle = b.color || "#00ff00";
      ctx.lineWidth = 2;
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

      const label = `${b.label ?? ""} ${typeof b.conf === "number" ? b.conf.toFixed(2) : ""}`.trim();
      if (label) {
        ctx.fillStyle = b.color || "#00ff00";
        ctx.font = "14px Arial";
        ctx.fillText(label, x1 + 4, Math.max(14, y1 + 16));
      }
    }
  };

  useEffect(() => {
    let cancelled = false;
    const video = videoRef.current;
    if (!video) return;

    async function startCamera() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user" },
          audio: false,
        });
        if (cancelled) return;
        video.srcObject = stream;
        await video.play();
        const canvas = canvasRef.current;
        if (canvas) {
          canvas.width = video.videoWidth || 640;
          canvas.height = video.videoHeight || 480;
        }
      } catch (e) {
        console.error("Camera error:", e);
      }
    }

    startCamera();
    return () => {
      cancelled = true;
      try {
        const stream = video?.srcObject;
        if (stream) stream.getTracks().forEach((t) => t.stop());
      } catch {
        // ignore
      }
    };
  }, []);

  useEffect(() => {
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;
    setWsStatus("connecting");

    ws.onopen = () => {
      setWsStatus("connected");
      onStatusChange?.("connected");
    };
    ws.onerror = () => {
      setWsStatus("error");
      onStatusChange?.("error");
    };
    ws.onclose = () => {
      setWsStatus("closed");
      onStatusChange?.("closed");
    };

    ws.onmessage = (evt) => {
      try {
        const payload = JSON.parse(evt.data);
        if (payload?.boxes) {
          lastBoxesRef.current = payload.boxes;
          drawOverlay();
        }
        onPayload?.(payload);
      } catch (e) {
        console.error("WS parse error:", e);
      }
    };

    return () => {
      try {
        ws.close();
      } catch {
        // ignore
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wsUrl]);

  useEffect(() => {
    let stop = false;

    async function sendFrameLoop() {
      while (!stop) {
        const ws = wsRef.current;
        const canvas = canvasRef.current;
        if (!stop && ws && ws.readyState === WebSocket.OPEN && canvas && !sendingRef.current) {
          sendingRef.current = true;
          try {
            // Ensure overlay uses current video frame.
            drawOverlay();

            const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.7));
            if (blob) {
              const buf = await blob.arrayBuffer();
              ws.send(buf);
            }
          } catch (e) {
            console.error("Send frame error:", e);
          } finally {
            sendingRef.current = false;
          }
        }
        const delayMs = Math.round(1000 / targetFps);
        await new Promise((r) => setTimeout(r, delayMs));
      }
    }

    sendFrameLoop();
    return () => {
      stop = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [targetFps]);

  return (
    <div>
      <div style={{ marginBottom: 8 }} className="muted">
        WebSocket: {wsStatus}
      </div>
      <div style={{ position: "relative" }}>
        <canvas ref={canvasRef} style={{ width: "100%", maxWidth: 920, borderRadius: 8, background: "#000" }} />
        <video ref={videoRef} style={{ display: "none" }} />
      </div>
    </div>
  );
}

