"""Trang HTML để người review event của detector pipeline: log gốc (trái, mọi đối tượng quanh sự kiện), kịch bản c2
trên esmini (phải), biểu đồ đại lượng detector dùng, các trường event và phiếu đánh giá (lưu localStorage, xuất CSV).
Dựa trên `viewer.py`."""
from __future__ import annotations

import html
import json
from pathlib import Path

TEMPLATE = r"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1f2933;--mute:#6b7280;--line:#e5e7eb;--ego:#2563eb;--act:#dc2626;--bgv:#8b95a5}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:16px 24px 4px}h1{font-size:20px;margin:0 0 4px}header p{margin:2px 0;color:#374151;max-width:1200px}
main{padding:8px 24px 32px}
.tablewrap{max-height:330px;overflow:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:5px 9px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{background:#f1f3f6;font-weight:600;font-size:13px;position:sticky;top:0;z-index:1}
td.num,th.num{text-align:right}#summary tbody tr{cursor:pointer}#summary tbody tr:hover{background:#eef4ff}#summary tbody tr.sel{background:#dbe8ff}
.tag{display:inline-block;padding:1px 7px;border-radius:9px;background:#eef0f3;font-size:12px;margin-right:3px}
.tag.cong{background:#fff1d6}.tag.nut_giao{background:#e3ecff}.tag.cat_ngang{background:#fde4e4}.tag.thang{background:#e5f5e9}
.v-ok{background:#dcfce7;color:#166534}.v-fp{background:#fee2e2;color:#991b1b}.v-unsure{background:#fef3c7;color:#92400e}
.bad{color:#b42318;font-weight:600}.mute{color:var(--mute)}
.filters{display:flex;gap:14px;align-items:center;margin:10px 0 8px;flex-wrap:wrap}
.filters select,.filters button{font:inherit;padding:3px 8px;border:1px solid #cbd2d9;border-radius:6px;background:#fff;cursor:pointer}
.toolbar{display:flex;flex-wrap:wrap;gap:14px;align-items:center;margin:10px 0 8px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px}
.toolbar button{font:inherit;padding:4px 12px;border:1px solid #cbd2d9;border-radius:6px;background:#fff;cursor:pointer}
.toolbar input[type=range]{width:360px;display:block;margin:0}
.slwrap{position:relative;width:360px;padding-bottom:7px}
.band{position:absolute;bottom:0;height:5px;border-radius:2px}.band.win{background:#fcd9a8}.band.ev{background:#f08c2e}.toolbar label{user-select:none;cursor:pointer}
#time{font-variant-numeric:tabular-nums;min-width:130px;display:inline-block}
.layout{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.panel h2{font-size:14px;margin:0;padding:8px 12px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:8px}
.panel h2 span{color:var(--mute);font-weight:400;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
canvas.map{display:block;width:100%;height:520px;background:#e9ecef;cursor:grab}
canvas#chart{display:block;width:100%;height:300px;background:#fff;cursor:crosshair}
.box{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin-top:12px}
.box h3{font-size:14px;margin:0 0 6px}
.note{color:#374151;font-size:13px;margin-top:6px}
.kv{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px 16px;font-size:13px}
.kv div{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.kv b{font-weight:600;color:#111827}
code{background:#f1f3f6;padding:0 4px;border-radius:4px}
.review{display:flex;gap:16px;align-items:flex-start;flex-wrap:wrap}
.review .opts{display:flex;gap:8px}.review .opts button{font:inherit;padding:6px 14px;border:1px solid #cbd2d9;border-radius:6px;background:#fff;cursor:pointer}
.review .opts button.on[data-v=ok]{background:#dcfce7;border-color:#16a34a}.review .opts button.on[data-v=fp]{background:#fee2e2;border-color:#dc2626}.review .opts button.on[data-v=unsure]{background:#fef3c7;border-color:#d97706}
.review select,.review textarea{font:inherit;border:1px solid #cbd2d9;border-radius:6px;padding:4px 6px}
.review textarea{width:420px;height:56px}
.legend{display:flex;gap:12px;color:var(--mute);font-size:12px;flex-wrap:wrap}.legend i{display:inline-block;width:12px;height:8px;border-radius:2px;margin-right:4px;vertical-align:middle}
details summary{cursor:pointer;font-weight:600}
pre{font-size:12px;background:#f8fafc;border:1px solid var(--line);border-radius:6px;padding:8px;max-height:300px;overflow:auto}
</style></head><body>
<header><h1>__TITLE__</h1>
<p id="intro"></p>
<p class="mute">Phím tắt: <code>J</code>/<code>K</code> ca sau/trước, <code>1</code> đúng, <code>2</code> sai, <code>3</code> không chắc, <code>Space</code> phát/dừng. Đánh giá lưu trong trình duyệt (localStorage), bấm "Xuất CSV" để lấy file.</p></header>
<main>
<div class="filters">
 <label>Loại <select id="fType"><option value="">tất cả</option><option value="cut_in">Cut-in</option><option value="hard_braking">Phanh gấp</option><option value="pedestrian_crossing">Người đi bộ</option></select></label>
 <label>Đánh giá <select id="fRev"><option value="">tất cả</option><option value="none">chưa đánh giá</option><option value="ok">đúng</option><option value="fp">sai</option><option value="unsure">không chắc</option></select></label>
 <span id="progress" class="mute"></span>
 <button id="export">Xuất CSV</button> <button id="clear">Xóa mọi đánh giá</button>
</div>
<div class="tablewrap"><table id="summary"><thead><tr><th>#</th><th>Ca</th><th>Loại</th><th>Đánh giá</th><th>Pipeline</th><th>Ego</th><th>Hình học</th><th>Số đo chính</th><th class="num">Cửa sổ (s)</th><th>Sát mép log</th><th>esmini</th><th class="num">Lệch tương đối lớn nhất (m)</th></tr></thead><tbody></tbody></table></div>

<div class="toolbar">
 <button id="play">▶ Phát</button><span class="slwrap"><input id="slider" type="range" min="0" max="1000" value="0"><span class="band win" id="bWin"></span><span class="band ev" id="bEv"></span></span><span id="time"></span>
 <button id="toEv">Tới sự kiện</button>
 <label><input type="checkbox" id="tOth" checked> Đối tượng khác</label>
 <label><input type="checkbox" id="tBg" checked> Xe + người đi bộ nền (esmini)</label>
 <label><input type="checkbox" id="tTrail" checked> Vệt Ego/Actor</label>
 <label><input type="checkbox" id="tGhost"> Bóng log trên esmini</label>
 <button id="fit">Vừa khung</button>
 <span class="legend"><span><i style="background:var(--ego)"></i>Ego / xe bị chen</span><span><i style="background:var(--act)"></i>Actor (đối tượng event)</span><span><i style="background:var(--bgv)"></i>Xe nền</span><span><i style="background:#c4b5fd"></i>Đối tượng khác (log)</span></span>
</div>
<div class="layout">
 <div class="panel"><h2>Log gốc <span>bản đồ AV2, mọi đối tượng trong 70 m</span></h2><canvas class="map" id="cLog"></canvas></div>
 <div class="panel"><h2>Kịch bản c2 trên esmini <span id="roadInfo"></span></h2><canvas class="map" id="cSim"></canvas></div>
</div>
<div class="box"><h3 id="chTitle">Đại lượng detector dùng</h3><canvas id="chart"></canvas><div class="legend" id="chLegend"></div><div class="note" id="chNote"></div></div>
<div class="box"><h3>Event detector trả ra</h3><div class="kv" id="fields"></div><div class="note" id="extra"></div></div>
<div class="box"><h3>Đánh giá của bạn</h3>
 <div class="review">
  <div class="opts"><button data-v="ok">1 · Đúng loại</button><button data-v="fp">2 · Sai (FP)</button><button data-v="unsure">3 · Không chắc</button></div>
  <label>Lý do <select id="reason"></select></label>
  <label>Ghi chú<br><textarea id="note" placeholder="vd: xe từ đường nhánh rẽ vào, không phải chen làn"></textarea></label>
  <label>Mốc thời gian đúng (nếu lệch)<br><select id="timing"><option value="">—</option><option value="ok">cửa sổ đúng</option><option value="early">sớm</option><option value="late">muộn</option><option value="partial">chỉ một phần</option></select></label>
 </div>
</div>
<div class="box"><details><summary>Cấu hình detector (DETECTOR_CFG)</summary><pre id="cfg"></pre></details></div>
</main>
<script>
const CASES = __DATA__;
const INFO = __INFO__;
const TAGS = {cong:"cong",nut_giao:"nút giao",cat_ngang:"cắt ngang",thang:"thẳng"};
const TYPES = {cut_in:"Cut-in",hard_braking:"Phanh gấp",pedestrian_crossing:"Người đi bộ"};
const REASONS = {
  cut_in:["xe chen từ đường nhánh/đường ngang rẽ vào","xe bị chen mới là xe đổi làn","hai xe cùng đổi làn / nhập làn","xe song song, không thật sự vào trước","đi qua giao lộ, quỹ đạo cắt nhau","track nhiễu / nhảy vị trí","khác"],
  hard_braking:["giảm tốc vừa phải, không gấp","dừng đèn / dừng bình thường","nhiễu tốc độ / track nhảy","xe đỗ, xe đi rất chậm","sát mép log (1,5 s đầu/cuối)","khác"],
  pedestrian_crossing:["đi dọc lề / vỉa hè, không băng qua","đứng chờ, rung nhiễu","người trong bãi đỗ / ngoài đường xe","băng qua nhưng không có xe liên quan","không phải người đi bộ (xe đạp, nhãn sai)","xe đã dừng / nhường, không có nguy cơ","người đi bộ ở xa đầu xe","khác"]};
const KEY = INFO.detector_version.startsWith("3.") ? "detector_review_v1" : `detector_review_${INFO.detector_version}`;
const $ = id => document.getElementById(id);
let C = null, CI = 0, T = 0, playing = false, last = 0, view = null, visible = [];
let REV = JSON.parse(localStorage.getItem(KEY) || "{}");
const fmt = (v, d=2) => v == null || !isFinite(v) ? "—" : Number(v).toFixed(d);
const save = () => { localStorage.setItem(KEY, JSON.stringify(REV)); refreshRows(); };
const VNAME = {ok:"đúng", fp:"sai", unsure:"không chắc"};

$("intro").innerHTML = `Event lấy thẳng từ detector của pipeline (<code>detect.process_scenario</code>, detector ${INFO.detector_version}) trên ${INFO.scenes_scanned} scene AV2 chọn ngẫu nhiên (seed ${INFO.seed}, không trùng 70 scene đã dùng cho hướng C), mỗi scene tối đa một ca, không lọc theo generator: có cả event pipeline loại (plausibility), ego minh họa (chỉ detector 3.x) và cut-in không đo được thời gian đổi làn.${INFO.counts ? ` Tổng event detector trả trên các scene đã quét: ${Object.entries(INFO.counts).map(([k, n]) => `${TYPES[k]} ${n}`).join(", ")}.` : ""} Kịch bản bên phải dựng bằng logic c2 (bản đồ AV2 → OpenDRIVE, chạy esmini cả đoạn log Ego và Actor cùng có mặt) chỉ để đối chiếu; câu hỏi chính là <b>detector có bắt đúng tình huống không</b>.`;
$("cfg").textContent = JSON.stringify(INFO.config, null, 1);

function keyNum(c){
  const e = c.det_event || {};
  if (c.event_type === "hard_braking") return `a<sub>min</sub> ${fmt(e.min_accel,1)} m/s², v ${fmt(e.v_start,1)}→${fmt(e.v_end,1)}, ${e.severity || ""}${e.actor_is_ego ? ", xe ghi log" : ""}`;
  if (c.event_type === "pedestrian_crossing") return `v ${fmt(e.v_ped,2)} m/s, dịch ${fmt(e.displacement,1)} m, vạch ${fmt(100*(e.in_crosswalk_ratio||0),0)}%`;
  return `hở ${fmt(e.gap_at_cut_in,1)} m, TTC ${fmt(e.ttc_at_cut_in,1)} s, v ${fmt(e.v_cutter,1)}/${fmt(e.v_follower,1)}, sang ${e.side === "left" ? "trái" : "phải"}${e.follower_is_ego ? ", bị chen = AV" : ""}`;
}

function buildRows(){
  const tb = document.querySelector("#summary tbody"); tb.innerHTML = "";
  CASES.forEach((c, i) => {
    const m = c.metrics || {}, tr = document.createElement("tr"), e = c.det_event || {};
    tr.dataset.i = i;
    tr.innerHTML = `<td>${i+1}</td><td>${c.id}</td><td>${TYPES[c.event_type]}</td><td class="rv"></td>
      <td>${c.plausibility && c.plausibility.length ? `<span class="bad">${c.pipeline}</span>` : c.pipeline}</td>
      <td>${c.ego_synthetic ? '<span class="mute">minh họa</span>' : "log"}</td>
      <td>${(c.tags||[]).map(t=>`<span class="tag ${t}">${TAGS[t]||t}</span>`).join("")}</td>
      <td>${keyNum(c)}</td><td class="num">${fmt(e.duration,1)}</td><td>${e.near_edge ? "có" : ""}</td>
      <td>${c.no_sim ? '<span class="mute">không dựng</span>' : c.sim_ok ? "chạy hết" : '<span class="bad">lỗi</span>'}</td>
      <td class="num">${fmt(m.max_rel_dev && m.max_rel_dev.d)}</td>`;
    tr.onclick = () => select(i); tb.appendChild(tr);
  });
  refreshRows();
}
function refreshRows(){
  const ft = $("fType").value, fr = $("fRev").value; visible = [];
  document.querySelectorAll("#summary tbody tr").forEach(tr => {
    const i = +tr.dataset.i, c = CASES[i], r = REV[c.id];
    const cell = tr.querySelector(".rv");
    cell.innerHTML = r && r.v ? `<span class="tag v-${r.v}">${VNAME[r.v]}</span>${r.reason ? `<span class="mute">${r.reason}</span>` : ""}` : "";
    const show = (!ft || c.event_type === ft) && (!fr || (fr === "none" ? !(r && r.v) : r && r.v === fr));
    tr.style.display = show ? "" : "none"; if (show) visible.push(i);
    tr.classList.toggle("sel", i === CI);
  });
  const per = {}; for (const c of CASES){ const k = c.event_type; per[k] = per[k] || {n:0, ok:0, fp:0, unsure:0}; per[k].n++; const r = REV[c.id]; if (r && r.v) per[k][r.v]++; }
  $("progress").innerHTML = Object.entries(per).map(([k, s]) => `${TYPES[k]}: ${s.ok + s.fp + s.unsure}/${s.n} đã xem (đúng ${s.ok}, sai ${s.fp}, ?${s.unsure})` + (s.ok + s.fp ? ` · tỉ lệ đúng ${fmt(s.ok/(s.ok+s.fp),2)}` : "")).join(" &nbsp;|&nbsp; ");
}

function at(tr, t){
  if (!tr) return null;
  const ts = tr.t; if (!ts || !ts.length || t < ts[0] - 1e-6 || t > ts[ts.length-1] + 1e-6) return null;
  let lo = 0, hi = ts.length - 1;
  while (hi - lo > 1){ const m = (lo + hi) >> 1; if (ts[m] <= t) lo = m; else hi = m; }
  const u = ts[hi] > ts[lo] ? Math.min(Math.max((t - ts[lo]) / (ts[hi] - ts[lo]), 0), 1) : 0;
  let dh = tr.h[hi] - tr.h[lo]; dh = Math.atan2(Math.sin(dh), Math.cos(dh));
  return {x: tr.x[lo] + u*(tr.x[hi]-tr.x[lo]), y: tr.y[lo] + u*(tr.y[hi]-tr.y[lo]), h: tr.h[lo] + u*dh};
}

function fit(){
  let xs = [], ys = [];
  for (const src of [C.log, C.sim || {}]) for (const n of ["Ego","Actor"]) if (src[n]){ xs = xs.concat(src[n].x); ys = ys.concat(src[n].y); }
  const minx = Math.min(...xs), maxx = Math.max(...xs), miny = Math.min(...ys), maxy = Math.max(...ys);
  const cv = $("cLog"), w = cv.clientWidth, h = cv.clientHeight;
  const span = Math.max((maxx-minx + 20)/w, (maxy-miny + 20)/h) * 1.2 + 1e-9;
  view = {cx:(minx+maxx)/2, cy:(miny+maxy)/2, k: Math.min(1/span, 12)};
}
function setupCanvas(cv){
  const r = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(cv.clientWidth * r) || cv.height !== Math.round(cv.clientHeight * r)){ cv.width = cv.clientWidth * r; cv.height = cv.clientHeight * r; }
  const g = cv.getContext("2d"); g.setTransform(r,0,0,r,0,0); return g;
}
function P(cv, x, y){ return [cv.clientWidth/2 + (x - view.cx)*view.k, cv.clientHeight/2 - (y - view.cy)*view.k]; }
function poly(g, cv, pts, close){ g.beginPath(); pts.forEach((p, i) => { const [a, b] = P(cv, p[0], p[1]); i ? g.lineTo(a, b) : g.moveTo(a, b); }); if (close) g.closePath(); }
function drawMap(g, cv){
  for (const ln of C.map.lanes){ poly(g, cv, ln.poly, true); g.fillStyle = ln.inter ? "#c9ced6" : "#bfc5cd"; g.fill(); g.strokeStyle = "#f8fafc"; g.lineWidth = 1; g.stroke(); }
  for (const cw of C.map.crossings){ poly(g, cv, cw, true); g.fillStyle = "rgba(255,255,255,.75)"; g.fill(); g.strokeStyle = "#9aa3ad"; g.stroke(); }
}
function drawRoad(g, cv){
  for (const ln of (C.road.lane_polys || [])){ poly(g, cv, ln.poly, true); g.fillStyle = ln.inter ? "#c9ced6" : "#bfc5cd"; g.fill(); g.strokeStyle = "#f8fafc"; g.lineWidth = 1; g.stroke(); }
}
function trail(g, cv, tr, color, t){
  if (!tr) return;
  const pts = tr.x.map((x, i) => [x, tr.y[i]]);
  poly(g, cv, pts, false); g.strokeStyle = color; g.globalAlpha = .25; g.lineWidth = 2; g.stroke();
  const done = pts.filter((_, i) => tr.t[i] <= t + 1e-6);
  if (done.length > 1){ poly(g, cv, done, false); g.globalAlpha = .9; g.lineWidth = 2.5; g.stroke(); }
  // đoạn trong cửa sổ event đậm hơn
  if (C.event){ const ev = pts.filter((_, i) => tr.t[i] >= C.event[0] - 1e-6 && tr.t[i] <= C.event[1] + 1e-6);
    if (ev.length > 1){ poly(g, cv, ev, false); g.globalAlpha = .55; g.lineWidth = 6; g.stroke(); } }
  g.globalAlpha = 1;
}
const DIMS = {vehicle:[4.6,1.9], bus:[11,2.6], motorcyclist:[2,0.8], cyclist:[1.8,0.6], car:[4.5,1.8]};
function body(g, cv, s, color, kind, label, alpha){
  if (!s) return;
  const [px, py] = P(cv, s.x, s.y); g.save(); g.globalAlpha = alpha || 1; g.translate(px, py); g.rotate(-s.h);
  if (kind === "pedestrian"){ g.beginPath(); g.arc(0, 0, Math.max(0.45*view.k, 4), 0, 7); g.fillStyle = color; g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 1.5; g.stroke(); }
  else if (DIMS[kind]){ const [l, w] = DIMS[kind], L = l*view.k, W = w*view.k; g.fillStyle = color; g.fillRect(-L/2, -W/2, L, W); g.fillStyle = "rgba(255,255,255,.85)"; g.fillRect(L/2 - Math.max(L*.18, 2), -W/2, Math.max(L*.18, 2), W); }
  else { g.fillStyle = color; g.fillRect(-3, -3, 6, 6); }
  g.restore();
  if (label && alpha !== .35){ g.fillStyle = "#111827"; g.font = "600 11px system-ui"; g.fillText(label, px + 8, py - 8); }
}
function drawOthers(g, cv, t){
  if (!$("tOth").checked || !C.others) return;
  for (const o of C.others){
    const s = at(o, t); if (!s) continue;
    const col = o.type === "pedestrian" ? "#7c3aed" : o.cat === 0 ? "#ddd6fe" : "#c4b5fd";
    body(g, cv, s, col, o.type === "pedestrian" ? "pedestrian" : (DIMS[o.type] ? o.type : "other"), null, 1);
  }
}
function drawEntities(g, cv, src, t, ghost, isLog){
  if ($("tTrail").checked){ trail(g, cv, src.Ego, "#2563eb", t); trail(g, cv, src.Actor, "#dc2626", t); }
  for (const n of Object.keys(src)) if (n.startsWith("Bg") && $("tBg").checked){
    const ped = n.startsWith("BgPed");          // người đi bộ nền (R55): vẽ hình người, không phải hộp xe
    body(g, cv, at(src[n], t), ped ? "#64748b" : "#8b95a5", ped ? "pedestrian" : "car", isLog ? null : n, ghost ? .35 : 1);
  }
  body(g, cv, at(src.Ego, t), "#2563eb", "car", src.Ego ? `Ego ${isLog ? src.Ego.track_id : ""}` : null, ghost ? .35 : 1);
  body(g, cv, at(src.Actor, t), "#dc2626", src.Actor.kind, `Actor ${isLog ? src.Actor.track_id : ""}`, ghost ? .35 : 1);
}
function draw(){
  const cl = $("cLog"), gl = setupCanvas(cl); gl.clearRect(0, 0, cl.clientWidth, cl.clientHeight);
  drawMap(gl, cl); drawOthers(gl, cl, T);
  // trong panel log, xe nền vẽ như đối tượng khác cùng màu xám
  drawEntities(gl, cl, C.log, T, false, true);
  const cs = $("cSim"), gs = setupCanvas(cs); gs.clearRect(0, 0, cs.clientWidth, cs.clientHeight);
  drawRoad(gs, cs);
  if (C.sim){ if ($("tGhost").checked) drawEntities(gs, cs, C.log, T, true, false); drawEntities(gs, cs, C.sim, T, false, false); }
  else { gs.fillStyle = "#b42318"; gs.font = "600 13px system-ui"; wrapText(gs, C.no_sim || "esmini không tạo được quỹ đạo", 16, 28, cs.clientWidth - 32); }
  const inEv = C.event && T >= C.event[0] && T <= C.event[1];
  $("time").textContent = `t = ${T.toFixed(2)} / ${C.duration.toFixed(1)} s` + (inEv ? " · trong event" : "");
  drawChart();
}
function wrapText(g, s, x, y, w){ let line = ""; for (const word of s.split(" ")){ const t = line ? line + " " + word : word; if (g.measureText(t).width > w && line){ g.fillText(line, x, y); y += 18; line = word; } else line = t; } g.fillText(line, x, y); }

// ------------------------------------------------ biểu đồ bằng chứng
let CH = null;
function drawChart(){
  const cv = $("chart"), g = setupCanvas(cv), W = cv.clientWidth, H = cv.clientHeight; g.clearRect(0, 0, W, H);
  const E = C.evidence;
  if (!E || E.error){ g.fillStyle = "#b42318"; g.fillText(E ? E.error : "không có", 12, 20); return; }
  const nf = E.flags.length, fh = 12, padL = 56, padR = 56, top = 10, plotH = H - top - 26 - nf * (fh + 3), x0 = padL, x1 = W - padR;
  const tx = t => x0 + (t / C.duration) * (x1 - x0);
  const rng = ax => { let v = []; for (const s of E.series) if (s.axis === ax) v = v.concat(s.y.filter(y => y != null)); for (const h of E.hlines) if (h.axis === ax) v.push(h.y);
    if (!v.length) return [0, 1]; let a = Math.min(...v), b = Math.max(...v); if (b - a < 1e-6){ a -= 1; b += 1; } const p = (b - a) * .08; return [a - p, b + p]; };
  const RL = rng("l"), RR = rng("r");
  const ty = (y, R) => top + plotH - (y - R[0]) / (R[1] - R[0]) * plotH;
  CH = {x0, x1};
  if (C.event){ g.fillStyle = "rgba(240,140,46,.15)"; g.fillRect(tx(C.event[0]), top, tx(C.event[1]) - tx(C.event[0]), plotH); }
  if (C.window){ g.strokeStyle = "rgba(240,140,46,.5)"; g.setLineDash([3,3]); for (const w of C.window){ g.beginPath(); g.moveTo(tx(w), top); g.lineTo(tx(w), top + plotH); g.stroke(); } g.setLineDash([]); }
  g.strokeStyle = "#d1d5db"; g.strokeRect(x0, top, x1 - x0, plotH);
  g.font = "11px system-ui"; g.fillStyle = "#6b7280";
  for (const [R, side] of [[RL, "l"], [RR, "r"]]){
    for (let k = 0; k <= 4; k++){ const y = R[0] + (R[1] - R[0]) * k / 4, py = ty(y, R);
      g.textAlign = side === "l" ? "right" : "left"; g.fillText(y.toFixed(1), side === "l" ? x0 - 4 : x1 + 4, py + 3);
      if (side === "l"){ g.strokeStyle = "#f1f3f6"; g.beginPath(); g.moveTo(x0, py); g.lineTo(x1, py); g.stroke(); } } }
  g.textAlign = "left";
  for (const h of E.hlines){ const R = h.axis === "l" ? RL : RR, py = ty(h.y, R); g.strokeStyle = h.axis === "l" ? "#9ca3af" : "#93c5fd"; g.setLineDash([5,4]); g.beginPath(); g.moveTo(x0, py); g.lineTo(x1, py); g.stroke(); g.setLineDash([]);
    if (h.label){ g.fillStyle = "#6b7280"; g.fillText(h.label, h.axis === "l" ? x0 + 4 : x1 - 4 - g.measureText(h.label).width, py - 3); } }
  for (const s of E.series){ const R = s.axis === "l" ? RL : RR; g.strokeStyle = s.color; g.lineWidth = 1.8; if (s.dash) g.setLineDash([6,3]); g.beginPath(); let pen = false;
    s.y.forEach((y, i) => { if (y == null){ pen = false; return; } const px = tx(E.t[i]), py = ty(y, R); pen ? g.lineTo(px, py) : g.moveTo(px, py); pen = true; }); g.stroke(); g.setLineDash([]); g.lineWidth = 1; }
  let fy = top + plotH + 6;
  for (const f of E.flags){ g.fillStyle = "#f3f4f6"; g.fillRect(x0, fy, x1 - x0, fh); g.fillStyle = f.color;
    const dt = E.t.length > 1 ? E.t[1] - E.t[0] : .1;
    f.on.forEach((on, i) => { if (on) g.fillRect(tx(E.t[i] - dt/2), fy, Math.max(tx(dt) - tx(0), 1), fh); });
    g.fillStyle = "#374151"; g.textAlign = "right"; g.fillText(f.name, x0 - 4, fy + 10); g.textAlign = "left"; fy += fh + 3; }
  g.fillStyle = "#6b7280"; for (let s = 0; s <= C.duration + 1e-6; s += 1){ g.fillText(`${s}`, tx(s) - 3, H - 4); }
  g.strokeStyle = "#111827"; g.lineWidth = 1.5; g.beginPath(); g.moveTo(tx(T), top); g.lineTo(tx(T), fy); g.stroke(); g.lineWidth = 1;
}
$("chart").addEventListener("click", e => { if (!CH) return; const r = $("chart").getBoundingClientRect(); const u = (e.clientX - r.left - CH.x0) / (CH.x1 - CH.x0); T = Math.min(Math.max(u, 0), 1) * C.duration; sync(); });

// ------------------------------------------------ chọn ca, form
function select(i){
  CI = i; C = CASES[i]; T = C.event ? Math.max(C.event[0] - 1, 0) : 0; playing = false; $("play").textContent = "▶ Phát";
  refreshRows();
  const row = document.querySelector(`#summary tbody tr[data-i="${i}"]`); if (row) row.scrollIntoView({block:"nearest"});
  $("roadInfo").textContent = C.no_sim ? "không dựng" : C.road_label || "";
  const E = C.evidence || {};
  $("chTitle").textContent = `Đại lượng detector dùng — ${TYPES[C.event_type]} (track Actor ${C.actor_track}); bấm vào biểu đồ để tua`;
  $("chLegend").innerHTML = (E.series || []).map(s => `<span><i style="background:${s.color}"></i>${s.name} (trục ${s.axis === "l" ? "trái: " + E.left_label : "phải: " + E.right_label})</span>`).join("") + '<span><i style="background:rgba(240,140,46,.4)"></i>cửa sổ event</span>';
  $("chNote").textContent = E.note || "";
  const ev = C.det_event || {};
  $("fields").innerHTML = Object.entries(ev).map(([k, v]) => `<div title="${k} = ${v}"><span class="mute">${k}</span> <b>${typeof v === "number" ? (Number.isInteger(v) ? v : v.toFixed(3)) : v}</b></div>`).join("");
  const pl = Object.entries(C.placement || {}).map(([k, v]) => `<code>${k}</code>: ${v.mode === "lane" ? `theo làn (road ${v.road})` : "theo đường đi log"}`).join(" · ");
  const m = C.metrics || {};
  $("extra").innerHTML = `Scene <code>${C.scene_id}</code> · event #${C.id.split("-").pop()} trong ${C.n_events_in_scene} event của scene (${C.n_same_kind_in_scene} cùng loại) · khung ${ev.t_start}–${ev.t_end} của log (0–109), hiển thị t = 0 tại khung ${ev.t_start - Math.round(C.event[0]*10)}.<br>
    Ego = track <code>${C.ego_track ?? "—"}</code>${C.event_type === "cut_in" ? " (xe bị chen, chính là other_id)" : C.event_type === "hard_braking" ? " (xe chạy sau gần nhất, do generator chọn, không phải detector)" : " (xe đang tới gần, do generator chọn, không phải detector)"}, Actor = track <code>${C.actor_track}</code>.
    Pipeline: ${C.pipeline}${C.lc_duration_defaulted ? " · cut-in không đo được thời gian đổi làn (R26: sản phẩm không sinh .xosc)" : ""}.<br>
    ${C.no_sim ? `<span class="mute">Kịch bản: ${C.no_sim}</span>` : `Kịch bản c2: ${pl}. Lệch tương đối lớn nhất ${fmt(m.max_rel_dev && m.max_rel_dev.d)} m${C.errors ? ` · <span class="bad">esmini: ${C.errors.slice(0, 300)}</span>` : ""}.`}`;
  const band = (id, r) => { const b = $(id); if (!r){ b.style.display = "none"; return; } b.style.display = "";
    const a = Math.max(r[0], 0) / C.duration, z = Math.min(r[1], C.duration) / C.duration; b.style.left = `${a * 100}%`; b.style.width = `${Math.max(z - a, 0) * 100}%`; };
  band("bWin", C.window); band("bEv", C.event);
  const rs = $("reason"); rs.innerHTML = '<option value="">—</option>' + REASONS[C.event_type].map(r => `<option>${r}</option>`).join("");
  loadForm(); fit(); sync();
}
function loadForm(){
  const r = REV[C.id] || {};
  document.querySelectorAll(".review .opts button").forEach(b => b.classList.toggle("on", b.dataset.v === r.v));
  $("reason").value = r.reason || ""; $("note").value = r.note || ""; $("timing").value = r.timing || "";
}
function setRev(patch){ REV[C.id] = Object.assign({}, REV[C.id] || {}, patch, {at: new Date().toISOString()}); save(); loadForm(); }
document.querySelectorAll(".review .opts button").forEach(b => b.onclick = () => setRev({v: b.dataset.v}));
$("reason").onchange = e => setRev({reason: e.target.value});
$("note").oninput = e => setRev({note: e.target.value});
$("timing").onchange = e => setRev({timing: e.target.value});
$("export").onclick = () => {
  const cols = ["case_id","scene_id","event_index","event_type","actor_id","other_id","t_start","t_end","pipeline","ego_synthetic","verdict","reason","timing","note","reviewed_at"];
  const q = v => { v = v == null ? "" : String(v); return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  const rows = CASES.map(c => { const r = REV[c.id] || {}, e = c.det_event || {};
    return [c.id, c.scene_id, c.id.split("-").pop(), c.event_type, e.actor_id, e.other_id, e.t_start, e.t_end, c.pipeline, c.ego_synthetic, r.v, r.reason, r.timing, r.note, r.at].map(q).join(","); });
  const blob = new Blob(["﻿" + cols.join(",") + "\n" + rows.join("\n") + "\n"], {type:"text/csv"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `detector_review_${INFO.detector_version}.csv`; a.click();
};
$("clear").onclick = () => { if (confirm("Xóa mọi đánh giá đã lưu trong trình duyệt?")){ REV = {}; save(); loadForm(); } };
$("fType").onchange = refreshRows; $("fRev").onchange = refreshRows;

function sync(){ $("slider").value = Math.round(T / C.duration * 1000); draw(); }
function loop(ts){
  if (playing){ T += (ts - last) / 1000; if (T >= C.duration){ T = C.duration; playing = false; $("play").textContent = "▶ Phát"; } sync(); }
  last = ts; requestAnimationFrame(loop);
}
const togglePlay = () => { if (T >= C.duration) T = 0; playing = !playing; $("play").textContent = playing ? "⏸ Dừng" : "▶ Phát"; };
$("play").onclick = togglePlay;
$("toEv").onclick = () => { T = Math.max(C.event[0] - 1, 0); sync(); };
$("slider").oninput = e => { T = e.target.value / 1000 * C.duration; draw(); };
["tOth","tBg","tTrail","tGhost"].forEach(id => $(id).onchange = draw);
$("fit").onclick = () => { fit(); draw(); };
for (const id of ["cLog","cSim"]){
  const cv = $(id); let drag = null;
  cv.addEventListener("wheel", e => { e.preventDefault(); const f = e.deltaY < 0 ? 1.15 : 1/1.15; const r = cv.getBoundingClientRect();
    const mx = e.clientX - r.left - cv.clientWidth/2, my = e.clientY - r.top - cv.clientHeight/2;
    view.cx += mx/view.k*(1 - 1/f); view.cy -= my/view.k*(1 - 1/f); view.k *= f; draw(); }, {passive:false});
  cv.addEventListener("mousedown", e => drag = [e.clientX, e.clientY]);
  window.addEventListener("mouseup", () => drag = null);
  window.addEventListener("mousemove", e => { if (!drag) return; view.cx -= (e.clientX - drag[0])/view.k; view.cy += (e.clientY - drag[1])/view.k; drag = [e.clientX, e.clientY]; draw(); });
}
document.addEventListener("keydown", e => {
  if (["TEXTAREA","INPUT","SELECT"].includes(document.activeElement.tagName)) return;
  const pos = visible.indexOf(CI);
  if (e.key === "j" && pos < visible.length - 1) select(visible[pos + 1]);
  else if (e.key === "k" && pos > 0) select(visible[pos - 1]);
  else if (e.key === "1") setRev({v:"ok"}); else if (e.key === "2") setRev({v:"fp"}); else if (e.key === "3") setRev({v:"unsure"});
  else if (e.key === " "){ e.preventDefault(); togglePlay(); } else return;
});
window.addEventListener("resize", draw);
buildRows();
{ const h = location.hash.slice(1); select(Math.min(+h || 0, CASES.length - 1)); }
requestAnimationFrame(loop);
</script></body></html>
"""


def write_html(path: Path, cases: list[dict], info: dict) -> None:
    title = f"Review detector {info['detector_version']} — event của pipeline trên bản đồ AV2 (kịch bản c2)"
    data = json.dumps(cases, separators=(",", ":")).replace("</", "<\\/")
    page = (TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__INFO__", json.dumps(info).replace("</", "<\\/"))
            .replace("__DATA__", data))
    path.write_text(page, encoding="utf-8")
