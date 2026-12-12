"use client";

import { useEffect, useMemo, useRef, useState } from "react";

/** R64: phát lại log thật của ca mẫu (nhìn từ trên xuống) trên trang giới thiệu. Dữ liệu tĩnh trong /demo. */
type Track = { track_id: string; kind: string; t: number[]; x: number[]; y: number[]; h: number[]; speed: number[] };
type LogFile = {
  duration: number; entities: Record<string, Track>; others: Track[];
  map: { lanes: { left: number[][]; right: number[][]; intersection: boolean }[]; crossings: number[][][] };
};

const LOOP_S = 9;          // s phát lại mỗi vòng (log 0–9 s)
const TRAIL = 30;          // mẫu (3 s) vệt phía sau

function at(track: Track, t: number) {
  const n = track.t.length;
  if (!n || t < track.t[0] || t > track.t[n - 1]) return null;
  let i = 0;
  while (i < n - 2 && track.t[i + 1] < t) i++;
  const span = track.t[i + 1] - track.t[i] || 1;
  const k = Math.max(0, Math.min(1, (t - track.t[i]) / span));
  return { x: track.x[i] + (track.x[i + 1] - track.x[i]) * k, y: track.y[i] + (track.y[i + 1] - track.y[i]) * k, h: track.h[i], i };
}

export default function HeroReplay({ eventStart, eventEnd }: { eventStart: number; eventEnd: number }) {
  const [log, setLog] = useState<LogFile | null>(null);
  const [t, setT] = useState(eventEnd);
  const frame = useRef<number | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/demo/log.json").then(r => r.json()).then((d: LogFile) => { if (active) setLog(d); }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!log) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setT(eventEnd); return; }
    const end = Math.min(LOOP_S, log.duration);
    let start: number | null = null;
    const step = (now: number) => {
      if (start === null) start = now;
      setT(((now - start) / 1000) % end);
      frame.current = requestAnimationFrame(step);
    };
    frame.current = requestAnimationFrame(step);
    return () => { if (frame.current) cancelAnimationFrame(frame.current); };
  }, [log, eventEnd]);

  // Xoay hệ tọa độ để hướng ban đầu của ego chạy từ trái sang phải; khung bao quanh ego và xe chen.
  const view = useMemo(() => {
    if (!log) return null;
    const ego = log.entities.Ego, actor = log.entities.Actor;
    const a = -ego.h[0], c = Math.cos(a), s = Math.sin(a), ox = ego.x[0], oy = ego.y[0];
    const pt = (x: number, y: number): [number, number] => [(x - ox) * c - (y - oy) * s, -((x - ox) * s + (y - oy) * c)];
    // Khung đi theo ego (nhìn gần, xe đủ lớn); tâm dọc là trung bình ego và xe chen.
    const ys: number[] = [];
    for (const tr of [ego, actor]) tr.x.forEach((x, i) => ys.push(pt(x, tr.y[i])[1]));
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    return { pt, cy, rot: a };
  }, [log]);

  if (!log || !view) return <div className="hero-replay is-loading" aria-hidden="true" />;
  const { pt, cy, rot } = view;
  const egoNow = at(log.entities.Ego, t) ?? at(log.entities.Ego, log.entities.Ego.t[0])!;
  const W = 54, H = W * 0.5625;
  const box = { x: pt(egoNow.x, egoNow.y)[0] - W * 0.3, y: cy - H * 0.69, w: W, h: H };
  const path = (pts: number[][]) => pts.map(([x, y], i) => { const [px, py] = pt(x, y); return `${i ? "L" : "M"}${px.toFixed(2)},${py.toFixed(2)}`; }).join("");
  const inEvent = t >= eventStart && t <= eventEnd;
  const deg = (h: number) => -(h + rot) * 180 / Math.PI;

  const body = (tr: Track, cls: string, len = 4.6, wid = 1.9) => {
    const p = at(tr, t);
    if (!p) return null;
    const [x, y] = pt(p.x, p.y);
    const from = Math.max(0, p.i - TRAIL);
    const trail = tr.x.slice(from, p.i + 1).map((xx, k) => pt(xx, tr.y[from + k]));
    return <g key={tr.track_id} className={cls}>
      {trail.length > 1 && <polyline className="hero-trail" points={trail.map(q => q.map(v => v.toFixed(2)).join(",")).join(" ")} />}
      <rect x={x - len / 2} y={y - wid / 2} width={len} height={wid} rx={0.5} transform={`rotate(${deg(p.h)} ${x} ${y})`} />
    </g>;
  };

  return <figure className="hero-replay" aria-label="Phát lại log thật của ca cut-in mẫu, nhìn từ trên xuống">
    <svg viewBox={`${box.x} ${box.y} ${box.w} ${box.h}`} preserveAspectRatio="xMidYMid slice" role="img" aria-hidden="true">
      <rect x={box.x} y={box.y} width={box.w} height={box.h} className="hero-ground" />
      {log.map.lanes.map((lane, i) => <path key={i} className="hero-lane" d={`${path(lane.left)}${path([...lane.right].reverse()).replace(/^M/, "L")}Z`} />)}
      {log.map.lanes.map((lane, i) => <path key={`e${i}`} className="hero-lane-edge" d={path(lane.left)} />)}
      {log.others.map(tr => body(tr, tr.kind === "pedestrian" ? "hero-other is-ped" : "hero-other", tr.kind === "pedestrian" ? 0.8 : 4.4, tr.kind === "pedestrian" ? 0.8 : 1.8))}
      {Object.entries(log.entities).filter(([k]) => k !== "Ego" && k !== "Actor").map(([, tr]) => body(tr, "hero-other"))}
      {body(log.entities.Ego, "hero-ego")}
      {body(log.entities.Actor, `hero-actor${inEvent ? " is-active" : ""}`)}
    </svg>
    <div className="hero-replay-hud" aria-hidden="true">
      <span className={`hero-replay-state${inEvent ? " is-active" : ""}`}>{inEvent ? "Đang cut-in" : "Log gốc"}</span>
      <span className="hero-replay-time">{t.toFixed(1)} s</span>
    </div>
  </figure>;
}
