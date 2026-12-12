"use client";

import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import MediaTimeline, { type EventBand } from "./MediaTimeline";

/** Số thập phân kiểu Việt Nam (dấu phẩy) cho chữ hiển thị; tọa độ SVG vẫn dùng toFixed. */
const dec = (value: number, digits: number) => value.toFixed(digits).replace(".", ",");

type Series = { t: number[]; x: number[]; y: number[]; h: number[]; speed: number[] };
type Payload = {
  scenario_id: string; event_type: string; sim_status: string; ego_is_proxy: boolean | null; ego_track_id?: string | null; curved: boolean;
  road_geometry?: string | null;
  road: { lane_width: number; lanes_per_side: number; length: number };
  trajectory: { dt: number; duration: number; actor_kind: "car" | "pedestrian"; entities: Record<string, Series> & { Ego: Series; Actor: Series } };
  log: { t: number[]; rel: number[][] } | null;
};
type Lane = { road: string; junction: string; lane: number; type: string; polygon: number[][] };
type LogEntity = Series & { track_id: string; kind: string; object_type?: string };
type LogPayload = {
  dt: number; duration: number; entities: Record<string, LogEntity>; others: LogEntity[];
  map: { lanes: { left: number[][]; right: number[][]; intersection: boolean }[]; crossings: number[][][] };
};
type Pose = { x: number; y: number; h: number; speed: number };
type Frame = { pt: (x: number, y: number) => [number, number]; h: (h: number) => number };
type View = { x: number; y: number; w: number; h: number };

const VIEW_W = 80;          // m, bề ngang khung nhìn (đường thẳng mẫu và bản đồ một panel)
const AHEAD = 15;           // m, tâm khung nằm trước ego
const MAP_VIEW = { w: 80, h: 38, ahead: 10 };         // bản đồ AV2, một panel
const PAIR_VIEW = { w: 60, h: 44, ahead: 8 };         // bản đồ AV2, hai panel log | esmini
const TRAIL_S = 3;          // s, vệt lịch sử
const TRAIL_CHUNKS = 12;
// Khung bằng chứng luôn tối như mặt đường thử, cả ở giao diện sáng.
const COLOR = {
  ego: "#3ccf8e", car: "#ff9248", ped: "#ff5c9a", obstacle: "#e8c547", bg: "#8b9298", bgPed: "#c79bb0", other: "#5d656b",
  ground: "#1b1f22", road: "#2c3135", junction: "#30363b", bike: "#2a3a33", crossing: "#e9ece6",
  lane: "#e9ece6", edge: "#f4f1e6", tick: "#7d868c",
};

/** Vị trí tại thời điểm t (nội suy tuyến tính). `strict`: ngoài khoảng có mẫu thì null (đối tượng log xuất hiện giữa chừng). */
function poseAt(s: Series, t: number, strict = false): Pose | null {
  const n = s.t.length;
  if (!n) return null;
  if (strict && (t < s.t[0] - 0.05 || t > s.t[n - 1] + 0.05)) return null;
  if (t <= s.t[0]) return { x: s.x[0], y: s.y[0], h: s.h[0], speed: s.speed[0] };
  if (t >= s.t[n - 1]) return { x: s.x[n - 1], y: s.y[n - 1], h: s.h[n - 1], speed: s.speed[n - 1] };
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (s.t[mid] <= t) lo = mid; else hi = mid; }
  const k = (t - s.t[lo]) / Math.max(s.t[hi] - s.t[lo], 1e-9);
  const lerp = (a: number[]) => a[lo] + (a[hi] - a[lo]) * k;
  return { x: lerp(s.x), y: lerp(s.y), h: s.h[lo], speed: lerp(s.speed) };
}

/** Các đoạn vệt lịch sử [t−3 s, t], mờ dần về phía cũ. */
function trail(s: Series, t: number, now: Pose | null): { pts: string; opacity: number }[] {
  const pts: [number, number][] = [];
  for (let i = 0; i < s.t.length && s.t[i] <= t; i++) if (s.t[i] >= t - TRAIL_S) pts.push([s.x[i], -s.y[i]]);
  if (now) pts.push([now.x, -now.y]);
  if (pts.length < 2) return [];
  const size = Math.ceil(pts.length / TRAIL_CHUNKS);
  const out = [];
  for (let c = 0; c * size < pts.length - 1; c++) {
    const seg = pts.slice(c * size, Math.min((c + 1) * size + 1, pts.length));
    const total = Math.ceil((pts.length - 1) / size);
    out.push({ pts: seg.map(p => p.join(",")).join(" "), opacity: 0.05 + 0.55 * (c + 1) / total });
  }
  return out;
}

/** Khung tọa độ: gốc tại (x0, y0), trục x theo hướng h0 (Ego log lúc t = 0, hoặc Ego esmini khi không có log). */
function makeFrame(x0: number, y0: number, h0: number): Frame {
  const c = Math.cos(h0), s = Math.sin(h0);
  return { pt: (x, y) => [(x - x0) * c + (y - y0) * s, -(x - x0) * s + (y - y0) * c], h: h => h - h0 };
}

function toFrame<T extends Series>(s: T, f: Frame): T {
  const xy = s.x.map((x, i) => f.pt(x, s.y[i]));
  return { ...s, x: xy.map(p => p[0]), y: xy.map(p => p[1]), h: s.h.map(f.h) };
}

function svgPoints(pts: number[][], f: Frame): string {
  return pts.map(([x, y]) => { const [u, v] = f.pt(x, y); return `${u.toFixed(2)},${(-v).toFixed(2)}`; }).join(" ");
}

function Car({ p, color, ghost = false, small = false }: { p: Pose; color: string; ghost?: boolean; small?: boolean }) {
  const [l, w] = small ? [4.2, 1.8] : [4.5, 1.8];
  return <g transform={`translate(${p.x} ${-p.y}) rotate(${(-p.h * 180) / Math.PI})`}>
    {ghost
      ? <rect x={-l / 2} y={-w / 2} width={l} height={w} rx={0.55} fill="none" stroke={color} strokeWidth={0.16} strokeDasharray="0.6 0.4" />
      : <>
        <rect x={-l / 2} y={-w / 2} width={l} height={w} rx={0.55} fill={color} stroke="#0d1012" strokeWidth={0.12} />
        <rect x={0.7} y={-0.7} width={0.9} height={1.4} rx={0.2} fill="#0d1012" opacity={0.45} />
      </>}
  </g>;
}

function Ped({ p, color = COLOR.ped, ghost = false, scale = 1 }: { p: Pose; color?: string; ghost?: boolean; scale?: number }) {
  return <g transform={`translate(${p.x} ${-p.y}) scale(${scale})`}>
    {ghost
      ? <circle r={0.55} fill="none" stroke={color} strokeWidth={0.16} strokeDasharray="0.5 0.35" />
      : <><circle r={0.55} fill={color} stroke="#0d1012" strokeWidth={0.12} /><circle cy={-0.95} r={0.3} fill={color} /></>}
  </g>;
}

function Cyclist({ p, color }: { p: Pose; color: string }) {
  return <g transform={`translate(${p.x} ${-p.y}) rotate(${(-p.h * 180) / Math.PI})`}>
    <rect x={-0.9} y={-0.3} width={1.8} height={0.6} rx={0.25} fill={color} stroke="#0d1012" strokeWidth={0.1} />
  </g>;
}

/** Thực thể của esmini/log theo tên: Ego, Actor, Obstacle (cut-out, R58), xe nền `Bg*`, người đi bộ nền `BgPed*`. */
function Named({ name, p, actorPed, ghost = false }: { name: string; p: Pose; actorPed: boolean; ghost?: boolean }) {
  if (name === "Ego") return <Car p={p} color={COLOR.ego} ghost={ghost} />;
  if (name === "Actor") return actorPed ? <Ped p={p} ghost={ghost} /> : <Car p={p} color={COLOR.car} ghost={ghost} />;
  if (name === "Obstacle") return <Car p={p} color={COLOR.obstacle} ghost={ghost} />;
  if (name.startsWith("BgPed")) return <Ped p={p} color={COLOR.bgPed} ghost={ghost} scale={0.85} />;
  return <Car p={p} color={COLOR.bg} ghost={ghost} />;
}

/** Thứ tự vẽ: nền trước, Ego/Actor sau cùng. */
const order = (name: string) => name === "Ego" ? 4 : name === "Actor" ? 3 : name === "Obstacle" ? 2 : name.startsWith("BgPed") ? 1 : 0;

function MapPanel({ title, sub, gap, view, children, label }: {
  title: string; sub: string; gap?: number | null; view: View; children: ReactNode; label: string;
}) {
  return <figure className="sim-stage sim-map-stage">
    <svg className="sim-svg" viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label={label}>
      <rect className="sim-ground" x={view.x} y={view.y} width={view.w} height={view.h} fill={COLOR.ground} />
      {children}
    </svg>
    <figcaption className="sim-panel-title"><b>{title}</b><span>{sub}</span></figcaption>
    {gap !== undefined && <span className="sim-panel-gap">cách nhau <b>{gap === null ? "–" : dec(gap, 1)}</b> m</span>}
  </figure>;
}

type CompareRow = { t: number; dLog: number | null; dSim: number | null; egoDev: number | null; actDev: number | null };
type Compare = {
  rows: CompareRow[];
  minLog: CompareRow | null; minSim: CompareRow | null; peak: CompareRow | null;
  rmseEgo: number | null; rmseAct: number | null;
};

const dist = (a: Pose | null, b: Pose | null) => a && b ? Math.hypot(a.x - b.x, a.y - b.y) : null;
const rms = (xs: (number | null)[]) => { const v = xs.filter((x): x is number => x !== null); return v.length ? Math.sqrt(v.reduce((a, x) => a + x * x, 0) / v.length) : null; };
function pick(rows: CompareRow[], score: (r: CompareRow) => number | null, better: (a: number, b: number) => boolean) {
  let best: CompareRow | null = null, bestScore = 0;
  for (const r of rows) { const v = score(r); if (v !== null && (best === null || better(v, bestScore))) { best = r; bestScore = v; } }
  return best;
}

/** Khoảng cách tâm Ego – đối tượng chính theo thời gian, log (nét đứt) và esmini; bấm để tua. */
function DistanceChart({ cmp, t, duration, actorLabel, onSeek }: { cmp: Compare; t: number; duration: number; actorLabel: string; onSeek: (t: number) => void }) {
  const W = 1000, H = 110;
  const values = cmp.rows.flatMap(r => [r.dLog, r.dSim]).filter((v): v is number => v !== null);
  if (values.length < 2 || duration <= 0) return null;
  const step = Math.max(1, Math.ceil((Math.max(...values) - Math.min(...values)) / 3));
  const lo = Math.max(0, Math.floor(Math.min(...values) / step) * step), hi = Math.ceil(Math.max(...values) / step) * step + (Math.max(...values) % step === 0 ? step : 0);
  const x = (tt: number) => tt / duration * W, y = (v: number) => H - (v - lo) / Math.max(hi - lo, 1e-6) * H;
  const line = (key: "dLog" | "dSim") => cmp.rows.filter(r => r[key] !== null).map((r, i) => `${i ? "L" : "M"}${x(r.t).toFixed(1)},${y(r[key]!).toFixed(1)}`).join(" ");
  const both = cmp.rows.filter(r => r.dLog !== null && r.dSim !== null);
  const band = both.length > 1 ? `M${both.map(r => `${x(r.t).toFixed(1)},${y(r.dLog!).toFixed(1)}`).join(" L")} L${[...both].reverse().map(r => `${x(r.t).toFixed(1)},${y(r.dSim!).toFixed(1)}`).join(" L")} Z` : "";
  const ticks = [hi, (hi + lo) / 2, lo];
  return <div className="sim-chart">
    <div className="sim-chart-head">
      <b>Khoảng cách Ego – {actorLabel.toLowerCase()}</b>
      <span className="sim-chart-key"><i className="is-log" />Log</span>
      <span className="sim-chart-key"><i className="is-sim" />esmini</span>
      <span className="sim-chart-key"><i className="is-gap" />Chênh lệch</span>
    </div>
    <div className="sim-chart-body">
      <div className="sim-chart-axis" aria-hidden="true">{ticks.map(v => <span key={v}>{Number.isInteger(v) ? v : dec(v, 1)} m</span>)}</div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`Khoảng cách Ego và ${actorLabel.toLowerCase()} theo thời gian trong log và esmini`}
        onPointerDown={e => { const r = e.currentTarget.getBoundingClientRect(); onSeek(Math.max(0, Math.min(duration, (e.clientX - r.left) / r.width * duration))); }}>
        {ticks.map(v => <line key={v} x1={0} x2={W} y1={y(v)} y2={y(v)} className="sim-chart-grid" vectorEffect="non-scaling-stroke" />)}
        {band && <path d={band} className="sim-chart-band" />}
        <path d={line("dLog")} className="sim-chart-log" vectorEffect="non-scaling-stroke" />
        <path d={line("dSim")} className="sim-chart-sim" vectorEffect="non-scaling-stroke" />
        <line x1={x(t)} x2={x(t)} y1={0} y2={H} className="sim-chart-cursor" vectorEffect="non-scaling-stroke" />
      </svg>
    </div>
  </div>;
}

export default function SimReplay({ scenarioId, reloadKey, request, isMock, endpoint, withLog = false, band }: {
  scenarioId: string; reloadKey: string; request: (url: string) => Promise<any>; isMock: boolean;
  endpoint?: string;
  /** R63: vùng sự kiện trên thanh thời gian và mốc thời gian trong log. */
  band?: EventBand;
  /** R56: kịch bản gốc trên bản đồ AV2 hiện thêm panel log gốc cạnh esmini (tab Kịch bản, chế độ Gốc). */
  withLog?: boolean;
}) {
  const [data, setData] = useState<Payload | null>(null);
  const [lanes, setLanes] = useState<Lane[] | null>(null);
  const [logData, setLogData] = useState<LogPayload | null>(null);
  const [error, setError] = useState("");
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [showLog, setShowLog] = useState(false);
  const last = useRef<number | null>(null);

  // Đổi kịch bản: dừng, về 0, bỏ response cũ về muộn.
  useEffect(() => {
    setPlaying(false); setT(0); setData(null); setLanes(null); setLogData(null); setError("");
    if (isMock) return;
    let active = true;
    request(endpoint ?? `/scenarios/${scenarioId}/trajectory`)
      .then((d: Payload) => {
        if (!active) return;
        setData(d);
        if (d.road_geometry !== "av2_c2") return;
        // Bản đồ và log là phần phụ: lỗi thì vẫn phát quỹ đạo esmini.
        request(`/scenarios/${scenarioId}/road`).then((r: { lanes: Lane[] }) => { if (active) setLanes(r.lanes); }).catch(() => { if (active) setLanes([]); });
        if (withLog) request(`/scenarios/${scenarioId}/log`).then((l: LogPayload) => { if (active) setLogData(l); }).catch(() => undefined);
      })
      .catch((e: unknown) => { if (active) setError(e instanceof Error ? e.message : String(e)); });
    return () => { active = false; };
  }, [scenarioId, reloadKey, isMock, request, endpoint, withLog]);

  const duration = data?.trajectory.duration ?? 0;
  useEffect(() => {
    if (!playing) { last.current = null; return; }
    let id = 0;
    const tick = (now: number) => {
      const dt = last.current === null ? 0 : (now - last.current) / 1000;
      last.current = now;
      setT(prev => Math.min(prev + dt * rate, duration));
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [playing, duration, rate]);
  useEffect(() => { if (playing && t >= duration) setPlaying(false); }, [playing, t, duration]);

  const isRealRoad = data?.road_geometry === "av2_c2";

  // Khung tọa độ bản đồ AV2: gốc là Ego log lúc t = 0 (hai panel cùng khung), không có log thì Ego esmini.
  const frame = useMemo<Frame | null>(() => {
    if (!data || !isRealRoad) return null;
    const e = logData?.entities.Ego ?? data.trajectory.entities.Ego;
    return makeFrame(e.x[0] ?? 0, e.y[0] ?? 0, e.h[0] ?? 0);
  }, [data, logData, isRealRoad]);

  const entities = useMemo(() => {
    if (!data) return null;
    const raw = data.trajectory.entities;
    if (!frame) return raw;
    const out: Record<string, Series> = {};
    for (const [k, v] of Object.entries(raw)) out[k] = toFrame(v, frame);
    return out as Record<string, Series> & { Ego: Series; Actor: Series };
  }, [data, frame]);

  const logView = useMemo(() => {
    if (!logData || !frame) return null;
    const named: Record<string, LogEntity> = {};
    for (const [k, v] of Object.entries(logData.entities)) named[k] = toFrame(v, frame);
    return {
      named, others: logData.others.map(o => toFrame(o, frame)),
      lanes: logData.map.lanes.map(ln => ({ pts: svgPoints([...ln.left, ...[...ln.right].reverse()], frame), inter: ln.intersection })),
      crossings: logData.map.crossings.map(c => svgPoints(c, frame)),
    };
  }, [logData, frame]);

  const roadShapes = useMemo(() => {
    if (!lanes || !frame) return null;
    return lanes.map((ln, i) => ({ key: `${ln.road}:${ln.lane}:${i}`, pts: svgPoints(ln.polygon, frame), type: ln.type, junction: ln.junction !== "-1" }));
  }, [lanes, frame]);

  // R56: chuỗi so sánh log ↔ esmini mỗi 0,1 s (cùng khung bản đồ), cho biểu đồ, mốc nhảy và số đo.
  const compare = useMemo<Compare | null>(() => {
    if (!logView || !entities || duration <= 0) return null;
    const L = logView.named;
    const rows: CompareRow[] = [];
    for (let k = 0; k * 0.1 <= duration + 1e-6; k++) {
      const tt = k / 10;
      const le = poseAt(L.Ego, tt, true), la = L.Actor ? poseAt(L.Actor, tt, true) : null;
      const se = poseAt(entities.Ego, tt), sa = poseAt(entities.Actor, tt);
      rows.push({ t: tt, dLog: dist(le, la), dSim: dist(se, sa), egoDev: dist(le, se), actDev: dist(la, sa) });
    }
    const dev = (r: CompareRow) => r.egoDev === null && r.actDev === null ? null : Math.max(r.egoDev ?? 0, r.actDev ?? 0);
    return {
      rows,
      minLog: pick(rows, r => r.dLog, (a, b) => a < b), minSim: pick(rows, r => r.dSim, (a, b) => a < b),
      peak: pick(rows, dev, (a, b) => a > b),
      rmseEgo: rms(rows.map(r => r.egoDev)), rmseAct: rms(rows.map(r => r.actDev)),
    };
  }, [logView, entities, duration]);

  // Trục ngang bao toàn bộ quỹ đạo đường thẳng mẫu (người đi bộ có thể đi xa ±25 m) — tính một lần.
  const yRange = useMemo(() => {
    if (!data || !entities) return [-9, 9];
    const lw = data.road.lane_width * data.road.lanes_per_side;
    const ys = [...entities.Ego.y, ...entities.Actor.y, lw, -lw];
    return [Math.min(-9, ...ys) - 2, Math.max(9, ...ys) + 2];
  }, [data, entities]);

  if (isMock) return <div className="sim-box sim-empty">Run mock không có quỹ đạo esmini để phát lại.</div>;
  if (error) return <div className="sim-box sim-empty">{error}</div>;
  if (!data || !entities) return <div className="sim-box sim-empty">Đang tải mô phỏng…</div>;

  const { Ego, Actor } = entities;
  const ped = data.trajectory.actor_kind === "pedestrian";
  const actorColor = ped ? COLOR.ped : COLOR.car;
  const ego = poseAt(Ego, t), act = poseAt(Actor, t);
  const others = Object.entries(entities).filter(([name]) => name.startsWith("Bg") || name === "Obstacle")
    .map(([name, series]) => ({ name, pose: poseAt(series, t) }))
    .filter((item): item is { name: string; pose: Pose } => item.pose !== null);
  const bgCars = others.filter(o => o.name.startsWith("Bg") && !o.name.startsWith("BgPed")).length;
  const bgPeds = others.filter(o => o.name.startsWith("BgPed")).length;
  const obstacle = others.find(o => o.name === "Obstacle")?.pose ?? null;
  const gap = ego && act ? Math.hypot(act.x - ego.x, act.y - ego.y) : null;
  const actorLabel = ped ? "Người đi bộ" : data.event_type === "cut_in" ? "Xe chen" : data.event_type === "hard_braking" ? "Xe phía trước"
    : data.event_type === "cut_out" ? "Xe tách làn" : data.event_type === "oncoming_intrusion" ? "Xe lấn làn" : "Đối tượng";
  const timeline = <MediaTimeline time={t} duration={duration} playing={playing} rate={rate} onRate={setRate} band={band}
    label="Thời gian mô phỏng" onPlay={() => { if (t >= duration) setT(0); setPlaying(p => !p); }}
    onSeek={value => { setPlaying(false); setT(value); }} />;
  const egoFlag = data.ego_is_proxy && !data.ego_track_id && <span className="sim-hud-flag">Ego là xe minh họa</span>;

  // ---------------------------------------------------------------- bản đồ AV2 (R55/R56)
  if (isRealRoad) {
    const logEgo = logView ? poseAt(logView.named.Ego, t, true) : null;
    const logAct = logView?.named.Actor ? poseAt(logView.named.Actor, t, true) : null;
    const center = logEgo ?? ego;
    const vp = logView ? PAIR_VIEW : MAP_VIEW;
    const view: View = center
      ? { x: center.x + vp.ahead * Math.cos(center.h) - vp.w / 2, y: -(center.y + vp.ahead * Math.sin(center.h)) - vp.h / 2, w: vp.w, h: vp.h }
      : { x: -vp.w / 2, y: -vp.h / 2, w: vp.w, h: vp.h };
    const egoDev = ego && logEgo ? Math.hypot(ego.x - logEgo.x, ego.y - logEgo.y) : null;
    const actDev = act && logAct ? Math.hypot(act.x - logAct.x, act.y - logAct.y) : null;

    const simLayer = <>
      {roadShapes?.map(r => <polygon key={r.key} points={r.pts} fill={r.type === "biking" ? COLOR.bike : r.junction ? COLOR.junction : COLOR.road}
        stroke={COLOR.lane} strokeWidth={0.08} strokeOpacity={0.35} />)}
      {logEgo && <Car p={logEgo} color={COLOR.ego} ghost />}
      {logAct && (ped ? <Ped p={logAct} ghost /> : <Car p={logAct} color={COLOR.car} ghost />)}
      {trail(Ego, t, ego).map((seg, i) => <polyline key={`e${i}`} points={seg.pts} fill="none" stroke={COLOR.ego} strokeWidth={0.5} strokeLinecap="round" opacity={seg.opacity} />)}
      {trail(Actor, t, act).map((seg, i) => <polyline key={`a${i}`} points={seg.pts} fill="none" stroke={actorColor} strokeWidth={ped ? 0.35 : 0.5} strokeLinecap="round" opacity={seg.opacity} />)}
      {[...others, ...(act ? [{ name: "Actor", pose: act }] : []), ...(ego ? [{ name: "Ego", pose: ego }] : [])]
        .sort((a, b) => order(a.name) - order(b.name))
        .map(o => <Named key={o.name} name={o.name} p={o.pose} actorPed={ped} />)}
    </>;
    const logGap = dist(logEgo, logAct);
    const simPanel = <MapPanel title="esmini" sub=".xosc + .xodr" gap={gap} view={view} label={`Mô phỏng esmini trên bản đồ AV2 tại ${dec(t, 2)} giây`}>
      {simLayer}
    </MapPanel>;

    let logPanel = null;
    if (logView) {
      const named = Object.entries(logView.named).map(([name, s]) => ({ name, pose: poseAt(s, t, true) }))
        .filter((o): o is { name: string; pose: Pose } => o.pose !== null).sort((a, b) => order(a.name) - order(b.name));
      logPanel = <MapPanel title="Log gốc" sub="bản đồ AV2" gap={logView.named.Actor ? logGap : undefined} view={view} label={`Log AV2 gốc tại ${dec(t, 2)} giây`}>
        {logView.lanes.map((ln, i) => <polygon key={i} points={ln.pts} fill={ln.inter ? COLOR.junction : COLOR.road} stroke={COLOR.lane} strokeWidth={0.08} strokeOpacity={0.35} />)}
        {logView.crossings.map((c, i) => <polygon key={`c${i}`} points={c} fill={COLOR.crossing} fillOpacity={0.12} stroke={COLOR.crossing} strokeOpacity={0.4} strokeWidth={0.1} />)}
        {trail(logView.named.Ego, t, logEgo).map((seg, i) => <polyline key={`le${i}`} points={seg.pts} fill="none" stroke={COLOR.ego} strokeWidth={0.5} strokeLinecap="round" opacity={seg.opacity} />)}
        {logView.named.Actor && trail(logView.named.Actor, t, logAct).map((seg, i) => <polyline key={`la${i}`} points={seg.pts} fill="none" stroke={actorColor} strokeWidth={ped ? 0.35 : 0.5} strokeLinecap="round" opacity={seg.opacity} />)}
        {logView.others.map(o => {
          const p = poseAt(o, t, true);
          if (!p) return null;
          if (o.kind === "pedestrian") return <Ped key={o.track_id} p={p} color={COLOR.other} scale={0.75} />;
          if (o.kind === "cyclist") return <Cyclist key={o.track_id} p={p} color={COLOR.other} />;
          if (o.kind === "car") return <Car key={o.track_id} p={p} color={COLOR.other} small />;
          return <rect key={o.track_id} x={p.x - 0.3} y={-p.y - 0.3} width={0.6} height={0.6} fill={COLOR.other} opacity={0.7} />;
        })}
        {named.map(o => <Named key={o.name} name={o.name} p={o.pose} actorPed={ped} />)}
      </MapPanel>;
    }

    const seek = (value: number) => { setPlaying(false); setT(value); };
    const fmt = (v: number | null | undefined, d = 1) => v === null || v === undefined ? "–" : dec(v, d);
    const peakDev = compare?.peak ? Math.max(compare.peak.egoDev ?? 0, compare.peak.actDev ?? 0) : null;
    const peakWho = compare?.peak && (compare.peak.actDev ?? -1) > (compare.peak.egoDev ?? -1) ? actorLabel.toLowerCase() : "Ego";

    return <div className={`sim-box${logPanel ? " sim-compare-box" : ""}`}>
      <div className="sim-legend-row" aria-label="Chú giải">
        <span><i style={{ background: COLOR.ego }} />Ego</span>
        <span><i style={{ background: actorColor }} />{actorLabel}</span>
        {(bgCars > 0 || bgPeds > 0 || logPanel) && <span><i style={{ background: COLOR.bg }} />Xe, người nền</span>}
        {logPanel && <span><i className="is-ghost" />Vị trí trong log</span>}
      </div>
      <div className={logPanel ? "sim-compare" : undefined}>
        {logPanel}
        {simPanel}
      </div>
      {(egoFlag || (lanes && !lanes.length)) && <div className="sim-notes">
        {egoFlag}
        {lanes && !lanes.length && <span className="sim-hud-flag">Không đọc được bản đồ OpenDRIVE của kịch bản</span>}
      </div>}
      {timeline}
      {compare && <div className="sim-jumps" role="group" aria-label="Nhảy tới mốc">
        {compare.peak && <button type="button" className="sim-jump is-peak" onClick={() => seek(compare.peak!.t)}>Lệch nhất <b>{dec(compare.peak.t, 1)} s</b></button>}
        {compare.minLog && <button type="button" className="sim-jump" onClick={() => seek(compare.minLog!.t)}>Gần nhất trong log <b>{dec(compare.minLog.t, 1)} s</b></button>}
        {compare.minSim && <button type="button" className="sim-jump" onClick={() => seek(compare.minSim!.t)}>Gần nhất trong esmini <b>{dec(compare.minSim.t, 1)} s</b></button>}
      </div>}
      {compare && <DistanceChart cmp={compare} t={t} duration={duration} actorLabel={actorLabel} onSeek={seek} />}
      {compare && <div className="sim-metrics">
        <div><small>Gần nhất · log / esmini</small><b>{fmt(compare.minLog?.dLog)} / {fmt(compare.minSim?.dSim)} m</b></div>
        <div><small>Lệch lớn nhất</small><b className="is-peak">{fmt(peakDev, 2)} m</b><span>{peakDev === null ? "" : `${peakWho}, lúc ${dec(compare.peak!.t, 1)} s`}</span></div>
        <div><small>RMSE lệch · Ego / {actorLabel.toLowerCase()}</small><b>{fmt(compare.rmseEgo, 2)} / {fmt(compare.rmseAct, 2)} m</b></div>
        <div><small>Lệch lúc này · Ego / {actorLabel.toLowerCase()}</small><b>{fmt(egoDev, 2)} / {fmt(actDev, 2)} m</b></div>
      </div>}
      <div className="sim-readout">
        <span className="sim-reading"><i style={{ background: COLOR.ego }} /><small>Ego</small><b>{ego ? dec(ego.speed, 1) : "–"}</b> m/s</span>
        <span className="sim-reading"><i style={{ background: actorColor }} /><small>{actorLabel}</small><b>{act ? dec(act.speed, 1) : "–"}</b> m/s</span>
        {obstacle && <span className="sim-reading"><i style={{ background: COLOR.obstacle }} /><small>Xe chắn</small><b>{dec(obstacle.speed, 1)}</b> m/s</span>}
        {bgCars > 0 && <span className="sim-reading"><i style={{ background: COLOR.bg }} /><small>Xe nền</small><b>{bgCars}</b></span>}
        {bgPeds > 0 && <span className="sim-reading"><i style={{ background: COLOR.bgPed }} /><small>Người đi bộ nền</small><b>{bgPeds}</b></span>}
      </div>
    </div>;
  }

  // ---------------------------------------------------------------- đường thẳng mẫu (biến thể, Run cũ)
  const x0 = (ego?.x ?? 0) + AHEAD - VIEW_W / 2;
  const [yMin, yMax] = yRange;
  const lw = data.road.lane_width, half = lw * data.road.lanes_per_side;
  const lines = Array.from({ length: 2 * data.road.lanes_per_side + 1 }, (_, i) => (i - data.road.lanes_per_side) * lw);
  const logPts = showLog && data.log ? data.log.t.map((lt, i) => {
    const e = poseAt(Ego, lt);
    return e ? [e.x + data.log!.rel[i][0], e.y + data.log!.rel[i][1], lt] : null;
  }).filter((p): p is number[] => p !== null) : [];
  const logPast = logPts.filter(p => p[2] <= t);
  const logNow = logPast.length ? logPast[logPast.length - 1] : undefined;

  // Thước đo: vạch mỗi 5 m, số mỗi 10 m, tính từ đầu xe ego.
  const egoX = ego?.x ?? 0;
  const ticks: number[] = [];
  for (let x = Math.ceil(x0 / 5) * 5; x <= x0 + VIEW_W; x += 5) ticks.push(x);
  const rulerY = -yMax + 0.4;

  return <div className="sim-box">
    <div className="sim-stage">
      <svg className="sim-svg" viewBox={`${x0} ${-yMax} ${VIEW_W} ${yMax - yMin}`} preserveAspectRatio="xMidYMid meet"
        role="img" aria-label={`Mô phỏng esmini nhìn từ trên xuống tại ${dec(t, 2)} giây`}>
        <rect className="sim-ground" x={x0} y={-yMax} width={VIEW_W} height={yMax - yMin} fill={COLOR.ground} />
        <rect x={x0} y={-half} width={VIEW_W} height={2 * half} fill={COLOR.road} />
        {lines.map(y => <line key={y} x1={x0} x2={x0 + VIEW_W} y1={-y} y2={-y} stroke={Math.abs(y) === half ? COLOR.edge : COLOR.lane}
          strokeWidth={Math.abs(y) === half || y === 0 ? 0.2 : 0.14} strokeDasharray={Math.abs(y) === half || y === 0 ? undefined : "3 3"} opacity={Math.abs(y) === half ? 0.9 : 0.6} />)}
        {ticks.map(x => <g key={x}>
          <line x1={x} x2={x} y1={rulerY} y2={rulerY + (Math.round(x - egoX) % 10 === 0 ? 1.1 : 0.6)} stroke={COLOR.tick} strokeWidth={0.12} />
          {Math.round(x - egoX) % 10 === 0 && <text x={x + 0.35} y={rulerY + 1.35} fill={COLOR.tick} fontSize={1.05} className="sim-ruler-label">{Math.round(x - egoX) > 0 ? "+" : ""}{Math.round(x - egoX)} m</text>}
        </g>)}
        {logPts.length > 1 && <polyline points={logPts.map(p => `${p[0]},${-p[1]}`).join(" ")} fill="none"
          stroke={actorColor} strokeWidth={0.2} strokeDasharray="0.8 0.6" opacity={0.8} />}
        {logNow && <circle cx={logNow[0]} cy={-logNow[1]} r={0.45} fill="none" stroke={actorColor} strokeWidth={0.18} />}
        {trail(Ego, t, ego).map((seg, i) => <polyline key={`e${i}`} points={seg.pts} fill="none" stroke={COLOR.ego} strokeWidth={0.5} strokeLinecap="round" opacity={seg.opacity} />)}
        {trail(Actor, t, act).map((seg, i) => <polyline key={`a${i}`} points={seg.pts} fill="none" stroke={actorColor} strokeWidth={ped ? 0.35 : 0.5} strokeLinecap="round" opacity={seg.opacity} />)}
        {others.map(item => <Named key={item.name} name={item.name} p={item.pose} actorPed={ped} />)}
        {ego && <Car p={ego} color={COLOR.ego} />}
        {act && (ped ? <Ped p={act} /> : <Car p={act} color={COLOR.car} />)}
      </svg>
      <div className="sim-hud">
        <span className="sim-hud-label">esmini, đường thẳng minh họa</span>
        {egoFlag}
        {data.curved && <span className="sim-hud-flag">Log gốc trên đường cong, đường thẳng tái hiện kém</span>}
      </div>
    </div>
    {timeline}
    <div className="sim-readout">
      <span className="sim-reading"><i style={{ background: COLOR.ego }} /><small>Ego</small><b>{ego ? dec(ego.speed, 1) : "–"}</b> m/s</span>
      <span className="sim-reading"><i style={{ background: actorColor }} /><small>{actorLabel}</small><b>{act ? dec(act.speed, 1) : "–"}</b> m/s</span>
      <span className="sim-reading"><small>Khoảng cách</small><b>{gap === null ? "–" : dec(gap, 1)}</b> m</span>
        {obstacle && <span className="sim-reading"><i style={{ background: COLOR.obstacle }} /><small>Xe chắn</small><b>{dec(obstacle.speed, 1)}</b> m/s</span>}
      {bgCars > 0 && <span className="sim-reading"><i style={{ background: COLOR.bg }} /><small>Xe nền</small><b>{bgCars}</b></span>}
      {data.log && <label className="sim-log"><input type="checkbox" checked={showLog} onChange={e => setShowLog(e.target.checked)} /> Quỹ đạo log (nét đứt)</label>}
    </div>
  </div>;
}
