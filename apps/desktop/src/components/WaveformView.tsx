import React, { useEffect, useRef } from "react";

export interface WaveformData {
  duration_s: number;
  bins: number;
  mins: number[];
  maxs: number[];
}

interface Props {
  waveform: WaveformData | null;
  curTime: number;
  duration: number;
  chords?: { start: number; end: number; label: string }[];
  sections?: { start: number; end: number; label: string }[];
  markers?: { start: number; end: number; label: string; color?: string }[];
  onSeek: (timeSec: number) => void;
}

export function WaveformView({ waveform, curTime, duration, chords = [], sections = [], markers = [], onSeek }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const totalDur = duration || waveform?.duration_s || 1;

  useEffect(() => {
    const cv = canvasRef.current;
    if (!cv || !waveform || !waveform.bins) return;
    const ctx = cv.getContext("2d");
    if (!ctx) return;

    const w = cv.width;
    const h = cv.height;
    const mid = h / 2;
    ctx.clearRect(0, 0, w, h);

    // Background
    ctx.fillStyle = "#0b0f17";
    ctx.fillRect(0, 0, w, h);

    // Section shading
    const secColors = ["rgba(79,140,255,0.08)", "rgba(46,204,113,0.08)", "rgba(241,196,15,0.08)", "rgba(155,89,182,0.08)"];
    sections.forEach((s, idx) => {
      const x1 = (s.start / totalDur) * w;
      const x2 = (s.end / totalDur) * w;
      ctx.fillStyle = secColors[idx % secColors.length];
      ctx.fillRect(x1, 0, Math.max(1, x2 - x1), h);
      ctx.fillStyle = "#8b98ae";
      ctx.font = "11px monospace";
      ctx.fillText(s.label, x1 + 4, 13);
    });

    // Finding / custom markers
    markers.forEach((m) => {
      const x1 = (m.start / totalDur) * w;
      const x2 = Math.max(x1 + 3, (m.end / totalDur) * w);
      ctx.fillStyle = m.color || "rgba(231, 76, 60, 0.25)";
      ctx.fillRect(x1, 0, x2 - x1, h);
    });

    // Center line
    ctx.strokeStyle = "#1f293a";
    ctx.beginPath();
    ctx.moveTo(0, mid);
    ctx.lineTo(w, mid);
    ctx.stroke();

    // Waveform bars
    const n = waveform.bins;
    const step = w / n;
    ctx.fillStyle = "#4f8cff";
    for (let i = 0; i < n; i++) {
      const x = i * step;
      const yTop = mid - waveform.maxs[i] * (mid - 18);
      const yBot = mid - waveform.mins[i] * (mid - 18);
      ctx.fillRect(x, yTop, Math.max(1, step - 0.3), Math.max(1, yBot - yTop));
    }

    // Chord strip at bottom
    if (chords.length) {
      ctx.fillStyle = "rgba(13,16,22,0.75)";
      ctx.fillRect(0, h - 18, w, 18);
      ctx.font = "10.5px monospace";
      let lastX = -40;
      chords.forEach((c) => {
        const x = (c.start / totalDur) * w;
        if (x - lastX >= 28) {
          ctx.fillStyle = "#cbd5e1";
          ctx.fillText(c.label, x + 2, h - 5);
          ctx.strokeStyle = "rgba(139,152,174,0.35)";
          ctx.beginPath();
          ctx.moveTo(x, h - 18);
          ctx.lineTo(x, h);
          ctx.stroke();
          lastX = x;
        }
      });
    }

    // Playhead
    const px = Math.min(w, Math.max(0, (curTime / totalDur) * w));
    ctx.strokeStyle = "#f97316";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, h);
    ctx.stroke();
    ctx.lineWidth = 1;
  }, [waveform, curTime, totalDur, chords, sections, markers]);

  const handleClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const frac = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    onSeek(frac * totalDur);
  };

  return (
    <canvas
      ref={canvasRef}
      width={920}
      height={140}
      onClick={handleClick}
      style={{ width: "100%", height: 140, borderRadius: 6, border: "1px solid var(--border)", cursor: "pointer", display: "block" }}
      title="Click to seek"
    />
  );
}

export function EnergyChart({ rmsDb }: { rmsDb: number[] }) {
  if (!rmsDb.length) return null;
  const min = Math.min(...rmsDb, -60);
  const max = Math.max(...rmsDb, -1);
  const span = Math.max(1, max - min);
  const pts = rmsDb
    .map((v, i) => `${((i / Math.max(1, rmsDb.length - 1)) * 600).toFixed(1)},${(55 - ((v - min) / span) * 48).toFixed(1)}`)
    .join(" ");
  return (
    <svg viewBox="0 0 600 60" style={{ width: "100%", height: 60, background: "#0b0f17", borderRadius: 6, border: "1px solid var(--border)" }}>
      <polyline fill="none" stroke="#2ecc71" strokeWidth="1.6" points={pts} />
    </svg>
  );
}
