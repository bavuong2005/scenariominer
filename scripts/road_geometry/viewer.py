"""Trang HTML so sánh log gốc (trái) với kịch bản chạy trên esmini (phải) cho các ca thử nghiệm."""
from __future__ import annotations

import html
import json
from pathlib import Path

TEMPLATE = r"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1f2933;--mute:#6b7280;--line:#e5e7eb;--ego:#2563eb;--act:#dc2626;--bgv:#8b95a5}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{padding:16px 24px 8px}h1{font-size:20px;margin:0 0 4px}
main{padding:8px 24px 32px}
table{border-collapse:collapse;width:100%;background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden;font-variant-numeric:tabular-nums}
th,td{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{background:#f1f3f6;font-weight:600;font-size:13px}
td.num,th.num{text-align:right}tbody tr{cursor:pointer}tbody tr:hover{background:#eef4ff}tbody tr.sel{background:#dbe8ff}
.tag{display:inline-block;padding:1px 7px;border-radius:9px;background:#eef0f3;font-size:12px;margin-right:3px}
.tag.cong{background:#fff1d6}.tag.nut_giao{background:#e3ecff}.tag.cat_ngang{background:#fde4e4}.tag.thang{background:#e5f5e9}
.bad{color:#b42318;font-weight:600}
.toolbar{display:flex;flex-wrap:wrap;gap:14px;align-items:center;margin:14px 0 8px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px 12px}
.toolbar button{font:inherit;padding:4px 12px;border:1px solid #cbd2d9;border-radius:6px;background:#fff;cursor:pointer}
.toolbar input[type=range]{width:360px;display:block;margin:0}
.slwrap{position:relative;width:360px;padding-bottom:7px}
.band{position:absolute;bottom:0;height:5px;border-radius:2px}.band.win{background:#fcd9a8}.band.ev{background:#f08c2e;height:5px}.toolbar label{user-select:none;cursor:pointer}
#time{font-variant-numeric:tabular-nums;min-width:110px;display:inline-block}
.panels{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.panel h2{font-size:14px;margin:0;padding:8px 12px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between}
.panel h2 span{color:var(--mute);font-weight:400}
canvas{display:block;width:100%;height:560px;background:#e9ecef;cursor:grab}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px}
.card .k{color:var(--mute);font-size:13px}.card .v{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}
.card .s{color:var(--mute);font-size:12px}.card.jump{cursor:pointer}.card.jump:hover{border-color:#93b4f5}
.extra{margin-top:12px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;color:#374151;font-size:13px}
.extra code{background:#f1f3f6;padding:0 4px;border-radius:4px}
.legend{display:flex;gap:14px;color:var(--mute);font-size:12px}.legend i{display:inline-block;width:12px;height:8px;border-radius:2px;margin-right:4px;vertical-align:middle}
</style></head><body>
<header><h1>__TITLE__</h1></header>
<main>
<table id="summary"><thead><tr><th>Ca</th><th>Loại</th><th>Hình học</th><th>esmini</th>
<th class="num">Ego lệch dọc (m)</th><th class="num">Ego lệch ngang (m)</th><th class="num">Actor lệch dọc (m)</th><th class="num">Actor lệch ngang (m)</th>
<th class="num">Gần nhất log (m)</th><th class="num">Gần nhất esmini (m)</th><th class="num">Lệch tương đối lớn nhất (m)</th>
<th class="num">RMSE lệch tương đối (m)</th><th class="num">Đường thẳng hiện tại: lệch lớn nhất (m)</th><th class="num win-col">Trong cửa sổ sự kiện: lệch lớn nhất (m)</th></tr></thead><tbody></tbody></table>
<div class="toolbar">
 <button id="play">▶ Phát</button><span class="slwrap"><input id="slider" type="range" min="0" max="1000" value="0"><span class="band win" id="bWin"></span><span class="band ev" id="bEv"></span></span><span id="time"></span>
 <label><input type="checkbox" id="tBg" checked> Xe nền</label>
 <label><input type="checkbox" id="tEgo" checked> Vệt Ego</label>
 <label><input type="checkbox" id="tAct" checked> Vệt Actor</label>
 <label><input type="checkbox" id="tGhost"> Bóng log trên esmini</label>
 <button id="fit">Vừa khung</button>
 <span class="legend"><span><i style="background:var(--ego)"></i>Ego</span><span><i style="background:var(--act)"></i>Actor</span><span><i style="background:var(--bgv)"></i>Xe nền</span></span>
</div>
<div class="panels">
 <div class="panel"><h2>Log gốc <span>bản đồ AV2</span></h2><canvas id="cLog"></canvas></div>
 <div class="panel"><h2>Kịch bản chạy trên esmini <span id="roadInfo"></span></h2><canvas id="cSim"></canvas></div>
</div>
<div class="cards">
 <div class="card jump" id="mLog"><div class="k">Gần nhất trong log</div><div class="v"></div><div class="s"></div></div>
 <div class="card jump" id="mSim"><div class="k">Gần nhất trong esmini</div><div class="v"></div><div class="s"></div></div>
 <div class="card jump" id="mDev"><div class="k">Lệch vị trí tương đối lớn nhất</div><div class="v"></div><div class="s"></div></div>
 <div class="card" id="mNow"><div class="k">Khoảng cách tâm hiện tại</div><div class="v"></div><div class="s"></div></div>
</div>
<div class="cards">
 <div class="card jump" id="eLon"><div class="k">Ego: lệch dọc lớn nhất</div><div class="v"></div><div class="s"></div></div>
 <div class="card jump" id="eLat"><div class="k">Ego: lệch ngang lớn nhất</div><div class="v"></div><div class="s"></div></div>
 <div class="card jump" id="aLon"><div class="k">Actor: lệch dọc lớn nhất</div><div class="v"></div><div class="s"></div></div>
 <div class="card jump" id="aLat"><div class="k">Actor: lệch ngang lớn nhất</div><div class="v"></div><div class="s"></div></div>
</div>
<div class="extra" id="extra"></div>
</main>
<script>
const CASES = __DATA__;
const TAGS = {cong:"cong",nut_giao:"nút giao",cat_ngang:"cắt ngang",thang:"thẳng"};
const TYPES = {cut_in:"Cut-in",hard_braking:"Phanh gấp",pedestrian_crossing:"Người đi bộ"};
const $ = id => document.getElementById(id);
let C = null, T = 0, playing = false, last = 0, view = null;
const fmt = (v, d=2) => v == null ? "—" : Number(v).toFixed(d);

const HAS_WIN = CASES.some(c => c.metrics_window);
function summary(){
  const tb = document.querySelector("#summary tbody");
  if (!HAS_WIN) document.querySelectorAll(".win-col").forEach(e => e.remove());
  CASES.forEach((c, i) => {
    const m = c.metrics || {}, tr = document.createElement("tr");
    tr.innerHTML = `<td>${c.id}</td><td>${TYPES[c.event_type]}</td><td>${c.tags.map(t=>`<span class="tag ${t}">${TAGS[t]||t}</span>`).join("")}</td>
      <td>${c.sim_ok ? "chạy hết" : '<span class="bad">lỗi</span>'}</td>
      ${["ego","actor"].flatMap(e => ["lon","lat"].map(k => `<td class="num">${fmt(m[e] && m[e][k] && m[e][k].d)}</td>`)).join("")}
      <td class="num">${fmt(m.closest_log&&m.closest_log.d)}</td><td class="num">${fmt(m.closest_sim&&m.closest_sim.d)}</td>
      <td class="num">${fmt(m.max_rel_dev&&m.max_rel_dev.d)}</td><td class="num">${fmt(m.rmse_rel)}</td><td class="num">${fmt(c.baseline_max_rel_dev)}</td>`
      + (HAS_WIN ? `<td class="num">${fmt(c.metrics_window && c.metrics_window.max_rel_dev && c.metrics_window.max_rel_dev.d)}</td>` : "");
    tr.onclick = () => select(i); tb.appendChild(tr);
  });
}

function at(tr, t){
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
  const span = Math.max((maxx-minx)/w, (maxy-miny)/h) * 1.35 + 1e-9;
  view = {cx:(minx+maxx)/2, cy:(miny+maxy)/2, k: Math.min(1/span, 12)};
}

function setupCanvas(cv){
  const r = window.devicePixelRatio || 1;
  if (cv.width !== cv.clientWidth * r){ cv.width = cv.clientWidth * r; cv.height = cv.clientHeight * r; }
  const g = cv.getContext("2d"); g.setTransform(r,0,0,r,0,0); return g;
}
function P(cv, x, y){ return [cv.clientWidth/2 + (x - view.cx)*view.k, cv.clientHeight/2 - (y - view.cy)*view.k]; }

function poly(g, cv, pts, close){
  g.beginPath(); pts.forEach((p, i) => { const [a, b] = P(cv, p[0], p[1]); i ? g.lineTo(a, b) : g.moveTo(a, b); }); if (close) g.closePath();
}

function drawMap(g, cv){
  for (const ln of C.map.lanes){ poly(g, cv, ln.poly, true); g.fillStyle = ln.inter ? "#c9ced6" : "#bfc5cd"; g.fill(); g.strokeStyle = "#f8fafc"; g.lineWidth = 1; g.stroke(); }
  for (const cw of C.map.crossings){ poly(g, cv, cw, true); g.fillStyle = "rgba(255,255,255,.75)"; g.fill(); g.strokeStyle = "#9aa3ad"; g.stroke(); }
}

function drawRoad(g, cv){
  if (C.road.lane_polys){
    for (const ln of C.road.lane_polys){ poly(g, cv, ln.poly, true); g.fillStyle = ln.inter ? "#c9ced6" : "#bfc5cd"; g.fill(); g.strokeStyle = "#f8fafc"; g.lineWidth = 1; g.stroke(); }
    return;
  }
  const L = C.road.lines; if (!L || !L.length) return;
  const outline = L[0].concat(L[L.length-1].slice().reverse());
  poly(g, cv, outline, true); g.fillStyle = "#bfc5cd"; g.fill();
  if (C.road.extra) for (const p of C.road.extra){ poly(g, cv, p, true); g.fillStyle = "#bfc5cd"; g.fill(); }
  L.forEach((line, i) => {
    poly(g, cv, line, false); g.strokeStyle = "#f8fafc"; g.lineWidth = (i === 0 || i === L.length-1) ? 2 : 1;
    g.setLineDash((i === 0 || i === L.length-1) ? [] : [8, 8]); g.stroke(); g.setLineDash([]);
  });
  if (C.road.marks) for (const line of C.road.marks){ poly(g, cv, line, false); g.strokeStyle = "#f8fafc"; g.lineWidth = 1; g.stroke(); }
}

function trail(g, cv, tr, color, t){
  if (!tr) return;
  const pts = tr.x.map((x, i) => [x, tr.y[i]]);
  poly(g, cv, pts, false); g.strokeStyle = color; g.globalAlpha = .25; g.lineWidth = 2; g.stroke();
  const done = pts.filter((_, i) => tr.t[i] <= t + 1e-6);
  if (done.length > 1){ poly(g, cv, done, false); g.globalAlpha = .9; g.lineWidth = 2.5; g.stroke(); }
  g.globalAlpha = 1;
}

function body(g, cv, s, color, kind, label, alpha){
  if (!s) return;
  const [px, py] = P(cv, s.x, s.y); g.save(); g.globalAlpha = alpha || 1; g.translate(px, py); g.rotate(-s.h);
  if (kind === "pedestrian"){ g.beginPath(); g.arc(0, 0, Math.max(0.45*view.k, 4), 0, 7); g.fillStyle = color; g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 1.5; g.stroke(); }
  else { const L = 4.5*view.k, W = 1.8*view.k; g.fillStyle = color; g.fillRect(-L/2, -W/2, L, W); g.fillStyle = "rgba(255,255,255,.85)"; g.fillRect(L/2 - Math.max(L*.18, 2), -W/2, Math.max(L*.18, 2), W); }
  g.restore();
  if (label && alpha !== .35){ g.fillStyle = "#111827"; g.font = "600 11px system-ui"; g.fillText(label, px + 8, py - 8); }
}

function drawEntities(g, cv, src, kinds, t, ghost){
  const bg = $("tBg").checked;
  if ($("tEgo").checked) trail(g, cv, src.Ego, "#2563eb", t);
  if ($("tAct").checked) trail(g, cv, src.Actor, "#dc2626", t);
  for (const n of Object.keys(src)){
    if (n.startsWith("Bg") && bg) body(g, cv, at(src[n], t), "#8b95a5", "car", n, ghost ? .35 : 1);
  }
  body(g, cv, at(src.Ego, t), "#2563eb", "car", "Ego", ghost ? .35 : 1);
  body(g, cv, at(src.Actor, t), "#dc2626", kinds.Actor, "Actor", ghost ? .35 : 1);
}

function draw(){
  const kinds = {Actor: C.log.Actor.kind};
  const cl = $("cLog"), gl = setupCanvas(cl); gl.clearRect(0, 0, cl.clientWidth, cl.clientHeight);
  drawMap(gl, cl); drawEntities(gl, cl, C.log, kinds, T);
  const cs = $("cSim"), gs = setupCanvas(cs); gs.clearRect(0, 0, cs.clientWidth, cs.clientHeight);
  drawRoad(gs, cs);
  if ($("tGhost").checked) drawEntities(gs, cs, C.log, kinds, T, true);
  if (C.sim) drawEntities(gs, cs, C.sim, kinds, T);
  else { gs.fillStyle = "#b42318"; gs.font = "600 14px system-ui"; gs.fillText("esmini không tạo được quỹ đạo", 16, 28); }
  const simEnd = C.sim && C.sim.Ego ? C.sim.Ego.t[C.sim.Ego.t.length - 1] : null;
  if (C.sim && C.window && (T < C.sim.Ego.t[0] - 1e-6 || T > simEnd + 1e-6)){
    gs.fillStyle = "rgba(255,255,255,.85)"; gs.fillRect(8, 8, 330, 26); gs.fillStyle = "#6b7280"; gs.font = "600 13px system-ui";
    gs.fillText(`Ngoài cửa sổ sự kiện: esmini chạy ${fmt(C.window[0],1)}–${fmt(C.window[1],1)} s`, 16, 26); }
  const inWin = C.window && T >= C.window[0] && T <= C.window[1], inEv = C.event && T >= C.event[0] && T <= C.event[1];
  $("time").textContent = `t = ${T.toFixed(2)} / ${C.duration.toFixed(1)} s` + (inEv ? " · sự kiện" : inWin ? " · cửa sổ sự kiện" : "");
  const el = at(C.log.Ego, T), al = at(C.log.Actor, T), es = C.sim && at(C.sim.Ego, T), as = C.sim && at(C.sim.Actor, T);
  const dl = el && al ? Math.hypot(al.x - el.x, al.y - el.y) : null, ds = es && as ? Math.hypot(as.x - es.x, as.y - es.y) : null;
  $("mNow").querySelector(".v").textContent = `${fmt(dl)} | ${fmt(ds)} m`;
  $("mNow").querySelector(".s").textContent = `log | esmini, chênh ${dl != null && ds != null ? fmt(Math.abs(ds - dl)) : "—"} m`;
  for (const [n, e] of [["Ego", "e"], ["Actor", "a"]]){
    const now = C.sim ? lonLat(C.log[n], C.sim[n], T) : null;
    for (const k of ["Lon", "Lat"]) $(e + k).querySelector(".now").textContent = now ? `${now[k.toLowerCase()] >= 0 ? "+" : ""}${fmt(now[k.toLowerCase()])} m` : "—";
  }
}

// lệch esmini so với log của một thực thể tại t, tách theo hướng đi của log (dọc: + = đi trước; ngang: + = lệch trái)
function lonLat(lg, sm, t){
  const l = at(lg, t), s = sm && at(sm, t); if (!l || !s) return null;
  const a = at(lg, Math.max(t - 0.1, lg.t[0])), b = at(lg, Math.min(t + 0.1, lg.t[lg.t.length - 1]));
  const th = Math.hypot(b.x - a.x, b.y - a.y) > 0.1 ? Math.atan2(b.y - a.y, b.x - a.x) : l.h;
  const dx = s.x - l.x, dy = s.y - l.y;
  return {lon: dx*Math.cos(th) + dy*Math.sin(th), lat: -dx*Math.sin(th) + dy*Math.cos(th)};
}

function card(id, m, sub){ const c = $(id); c.querySelector(".v").textContent = m ? `${fmt(m.d)} m` : "—"; c.querySelector(".s").textContent = m ? `${sub} lúc t = ${fmt(m.t, 1)} s (bấm để tới)` : ""; c.onclick = () => { if (m){ T = m.t; sync(); } }; }

function select(i){
  C = CASES[i]; T = C.window ? C.window[0] : 0; playing = false; $("play").textContent = "▶ Phát";
  document.querySelectorAll("#summary tbody tr").forEach((r, j) => r.classList.toggle("sel", j === i));
  const m = C.metrics || {};
  card("mLog", m.closest_log, "Khoảng cách tâm Ego–Actor"); card("mSim", m.closest_sim, "Khoảng cách tâm Ego–Actor");
  card("mDev", m.max_rel_dev, "|(Actor−Ego) esmini − (Actor−Ego) log|");
  const sgn = v => v == null ? "—" : `${v >= 0 ? "+" : ""}${fmt(v)} m`;
  for (const [e, id] of [["ego", "e"], ["actor", "a"]]) for (const [k, kk, txt] of [["lon", "Lon", "+ = esmini đi trước"], ["lat", "Lat", "+ = esmini lệch trái"]]){
    const v = m[e] && m[e][k], c = $(id + kk);
    c.querySelector(".v").textContent = v ? sgn(v.d) : "—";
    c.querySelector(".s").innerHTML = v ? `RMSE ${fmt(v.rmse)} m · lúc t = ${fmt(v.t, 1)} s · hiện tại <span class="now"></span><br>${txt}` : '<span class="now"></span>';
    c.onclick = () => { if (v){ T = v.t; sync(); } };
  }
  $("roadInfo").textContent = C.road_label || (`${C.road.n_right} làn cùng chiều × ${fmt(C.road.width, 1)} m` + (C.road.extra_smooth ? `, cua được nắn (làm mượt thêm ${C.road.extra_smooth} lần)` : ""));
  const pl = Object.entries(C.placement).map(([k, v]) => `<code>${k}</code>: ${v.mode === "lane" ? `theo làn ${v.lane}` : "theo đường đi log"}${v.lc_start != null ? `, đổi làn lúc ${fmt(v.lc_start,1)} s trong ${fmt(v.lc_duration,1)} s` : ""}`).join(" · ");
  $("extra").innerHTML = `Scene <code>${C.scene_id}</code>, ego = track <code>${C.ego_track}</code>, actor = track <code>${C.actor_track}</code>, sự kiện bắt đầu t = ${fmt(C.t_event,1)} s.<br>
    Sai số vị trí tuyệt đối lớn nhất: Ego ${fmt(m.max_ego_err)} m, Actor ${fmt(m.max_actor_err)} m. RMSE lệch tương đối ${fmt(m.rmse_rel)} m. Đường thẳng hiện tại (generator 2.2.0) lệch tương đối lớn nhất ${fmt(C.baseline_max_rel_dev)} m.<br>
    Cách đặt: ${pl}${C.errors ? `<br><span class="bad">esmini: ${C.errors}</span>` : ""}`;
  const band = (id, r) => { const b = $(id); if (!r){ b.style.display = "none"; return; } b.style.display = "";
    const a = Math.max(r[0], 0) / C.duration, z = Math.min(r[1], C.duration) / C.duration;
    b.style.left = `${a * 100}%`; b.style.width = `${Math.max(z - a, 0) * 100}%`; };
  band("bWin", C.window); band("bEv", C.event);
  if (C.window && C.metrics_window){ const w = C.metrics_window;
    $("extra").innerHTML += `<br>Trong cửa sổ sự kiện ${fmt(C.window[0],1)}–${fmt(C.window[1],1)} s: gần nhất log ${fmt(w.closest_log.d)} m, esmini ${fmt(w.closest_sim.d)} m, lệch tương đối lớn nhất ${fmt(w.max_rel_dev.d)} m lúc t = ${fmt(w.max_rel_dev.t,1)} s, RMSE ${fmt(w.rmse_rel)} m, sai số tuyệt đối lớn nhất Ego ${fmt(w.max_ego_err)} m, Actor ${fmt(w.max_actor_err)} m.`; }
  fit(); sync();
}

function sync(){ $("slider").value = Math.round(T / C.duration * 1000); draw(); }

function loop(ts){
  if (playing){ T += (ts - last) / 1000; if (T >= C.duration){ T = C.duration; playing = false; $("play").textContent = "▶ Phát"; } sync(); }
  last = ts; requestAnimationFrame(loop);
}

$("play").onclick = () => { if (T >= C.duration) T = 0; playing = !playing; $("play").textContent = playing ? "⏸ Dừng" : "▶ Phát"; };
$("slider").oninput = e => { T = e.target.value / 1000 * C.duration; draw(); };
["tBg","tEgo","tAct","tGhost"].forEach(id => $(id).onchange = draw);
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
window.addEventListener("resize", draw);
summary();
{ const h = location.hash.slice(1).split("@"); select(Math.min(+h[0] || 0, CASES.length - 1)); if (h[1]){ T = Math.min(+h[1], C.duration); sync(); } }
requestAnimationFrame(loop);
</script></body></html>
"""


def write_html(path: Path, cases: list[dict], title: str) -> None:
    data = json.dumps(cases, separators=(",", ":")).replace("</", "<\\/")
    page = TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__DATA__", data)
    path.write_text(page, encoding="utf-8")
