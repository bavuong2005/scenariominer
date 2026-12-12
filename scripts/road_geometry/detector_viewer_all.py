"""Trang review cho `detector_review_all.py`: dùng lại giao diện `detector_viewer.TEMPLATE`, đổi sang
- 5 loại tình huống, lọc theo trạng thái pipeline và sát mép log;
- bảng tóm tắt nhúng trong HTML, dữ liệu từng ca tải khi mở (`<thư mục>/<ca>.js`, gọi `window.__case`);
- vẽ thêm Obstacle (cut-out) ở cả hai panel.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from detector_viewer import TEMPLATE as BASE


def _sub(s: str, old: str, new: str, count: int = 1) -> str:
    n = s.count(old)
    if n != count:
        raise ValueError(f"template đổi: {n} lần '{old[:70]}'")
    return s.replace(old, new)


def _resub(pat: str, new: str, s: str) -> str:
    out, n = re.subn(pat, lambda _: new, s, count=1, flags=re.S)
    if n != 1:
        raise ValueError(f"template đổi: không khớp '{pat[:60]}'")
    return out


def _template() -> str:
    t = BASE
    t = _sub(t, '<option value="pedestrian_crossing">Người đi bộ</option></select></label>',
             '<option value="pedestrian_crossing">Người đi bộ</option><option value="oncoming_intrusion">Lấn làn ngược chiều</option>'
             '<option value="cut_out">Cut-out</option></select></label>\n'
             ' <label>Pipeline <select id="fSt"><option value="">tất cả</option><option value="keep">giữ (có .xosc chạy được)</option>'
             '<option value="drop">bị loại / không sinh .xosc</option></select></label>\n'
             ' <label>Sát mép log <select id="fEdge"><option value="">tất cả</option><option value="0">không</option><option value="1">có</option></select></label>')
    t = _sub(t, '<th>Pipeline</th><th>Ego</th><th>Hình học</th><th>Số đo chính</th><th class="num">Cửa sổ (s)</th><th>Sát mép log</th>'
                '<th>esmini</th><th class="num">Lệch tương đối lớn nhất (m)</th>',
             '<th>Pipeline</th><th>Hình học</th><th>Số đo chính</th><th class="num">Event (s)</th><th>Sát mép log</th>'
             '<th>Xung đột esmini</th><th class="num">Lệch esmini–log lớn nhất (m)</th>')
    t = _sub(t, '<span><i style="background:var(--bgv)"></i>Xe nền</span>',
             '<span><i style="background:#ca8a04"></i>Obstacle (cut-out)</span><span><i style="background:var(--bgv)"></i>Xe nền</span>')
    t = _sub(t, '<span>bản đồ AV2, mọi đối tượng trong 70 m</span>', '<span>bản đồ AV2, mọi đối tượng trong 70 m, cả đoạn Ego/Actor có mặt</span>')
    t = _sub(t, 'Kịch bản c2 trên esmini <span id="roadInfo"></span>', 'Kịch bản c2 của pipeline trên esmini (cửa sổ sự kiện) <span id="roadInfo"></span>')
    t = _sub(t, "const nf = E.flags.length, fh = 12, padL = 56,", "const nf = E.flags.length, fh = 12, padL = 170,")
    t = _sub(t, "</style>", "#summary td:nth-child(7){white-space:normal;min-width:240px}\n</style>")
    t = _sub(t, '<i style="background:var(--ego)"></i>Ego / xe bị chen', '<i style="background:var(--ego)"></i>Ego (xe bị ảnh hưởng, other_id)')
    t = _sub(t, "const CASES = __DATA__;", """const CASES = __DATA__;
const PAY = {}; let WANT = null;
window.__case = (id, p) => { PAY[id] = p; if (WANT === id) show(id); };""")
    t = _sub(t, 'const TYPES = {cut_in:"Cut-in",hard_braking:"Phanh gấp",pedestrian_crossing:"Người đi bộ"};',
             'const TYPES = {cut_in:"Cut-in",hard_braking:"Phanh gấp",pedestrian_crossing:"Người đi bộ",oncoming_intrusion:"Lấn làn ngược chiều",cut_out:"Cut-out"};')
    t = _sub(t, '"xe đã dừng / nhường, không có nguy cơ","người đi bộ ở xa đầu xe","khác"]};',
             '"xe đã dừng / nhường, không có nguy cơ","người đi bộ ở xa đầu xe","khác"],\n'
             '  oncoming_intrusion:["chỉ cắt cua / đè vạch, không thật sự sang làn ngược","bản đồ làn sai / thiếu làn đúng chiều",'
             '"đường một chiều hoặc làn đảo chiều","vượt xe đỗ / vật cản hợp lệ","xe bị ảnh hưởng không thật sự đối đầu",'
             '"trong / sát giao lộ, xe đang rẽ","xe đi lùi / track nhiễu","khác"],\n'
             '  cut_out:["Actor rẽ khỏi đường (nhánh, giao lộ), không đổi làn","Obstacle không thật sự chắn đường ego",'
             '"Obstacle là xe đỗ bên lề / làn khác","ego cũng đổi làn / không giữ làn","Actor không thật sự ở trước ego",'
             '"không có nguy cơ (ego đã chậm / dừng)","track nhiễu / nhảy vị trí","khác"]};')
    t = _sub(t, 'const KEY = INFO.detector_version.startsWith("3.") ? "detector_review_v1" : `detector_review_${INFO.detector_version}`;',
             'const KEY = `detector_review_all_${INFO.detector_version}`;')
    # intro
    t = _resub(r'\$\("intro"\)\.innerHTML = `.*?`;\n', INTRO + "\n", t)
    # số đo chính + bảng
    t = _resub(r"function keyNum\(c\)\{.*?\n\}\n", KEYNUM + "\n", t)
    t = _resub(r"function buildRows\(\)\{.*?\n\}\nfunction refreshRows\(\)\{.*?\n\s*tr\.style\.display", ROWS, t)
    t = _sub(t, "const ft = $(\"fType\").value, fr = $(\"fRev\").value; visible = [];",
             "const ft = $(\"fType\").value, fr = $(\"fRev\").value, fs = $(\"fSt\").value, fe = $(\"fEdge\").value; visible = [];")
    t = _sub(t, 'const show = (!ft || c.event_type === ft) && (!fr || (fr === "none" ? !(r && r.v) : r && r.v === fr));',
             'const show = (!ft || c.event_type === ft) && (!fr || (fr === "none" ? !(r && r.v) : r && r.v === fr))\n'
             '      && (!fs || (fs === "keep") === (c.status === "giu")) && (!fe || (fe === "1") === !!c.near_edge);')
    t = _sub(t, '$("fType").onchange = refreshRows; $("fRev").onchange = refreshRows;',
             '$("fType").onchange = refreshRows; $("fRev").onchange = refreshRows; $("fSt").onchange = refreshRows; $("fEdge").onchange = refreshRows;')
    # Obstacle
    t = _sub(t, 'if ($("tTrail").checked){ trail(g, cv, src.Ego, "#2563eb", t); trail(g, cv, src.Actor, "#dc2626", t); }',
             'if ($("tTrail").checked){ trail(g, cv, src.Ego, "#2563eb", t); trail(g, cv, src.Actor, "#dc2626", t); if (src.Obstacle) trail(g, cv, src.Obstacle, "#ca8a04", t); }\n'
             '  if (src.Obstacle) body(g, cv, at(src.Obstacle, t), "#ca8a04", "car", `Obstacle ${isLog ? src.Obstacle.track_id : ""}`, ghost ? .35 : 1);')
    t = _sub(t, 'for (const n of ["Ego","Actor"]) if (src[n]){', 'for (const n of ["Ego","Actor","Obstacle"]) if (src[n]){')
    # chọn ca: tải payload
    t = _sub(t, "function select(i){\n  CI = i; C = CASES[i];", SELECT + "\nfunction show(id){\n  const i = CI; C = PAY[id];")
    t = _resub(r"  const pl = Object\.entries\(C\.placement.*?\n  const band =", EXTRA + "\n  const band =", t)
    t = _sub(t, '$("roadInfo").textContent = C.no_sim ? "không dựng" : C.road_label || "";',
             '$("roadInfo").textContent = C.pipeline;')
    t = _sub(t, 'const ev = C.det_event || {};\n  $("fields")', 'const ev = C.det_event || {};\n  $("fields")')
    t = _sub(t, "loadForm(); fit(); sync();\n}", "loadForm(); fit(); sync();\n}")
    # CSV
    t = _resub(r'\$\("export"\)\.onclick = \(\) => \{.*?\n\};\n', EXPORT + "\n", t)
    t = _sub(t, "function loadForm(){\n  const r = REV[C.id] || {};", "function loadForm(){\n  if (!C) return;\n  const r = REV[C.id] || {};")
    t = _sub(t, "function sync(){ $(\"slider\").value", "function sync(){ if (!C) return; $(\"slider\").value")
    t = _sub(t, "function draw(){\n", "function draw(){\n  if (!C) return;\n")
    t = _sub(t, "  if (playing){ T +=", "  if (playing && C){ T +=")
    return t


INTRO = r'''$("intro").innerHTML = `Mọi event detector ${INFO.detector_version} của pipeline (<code>detect.process_scenario</code>, cả 5 loại) trên ${INFO.scenes} scene AV2 ở <code>${INFO.data_dir}</code>${INFO.scene_errors ? ` (${INFO.scene_errors} scene đọc lỗi)` : ""}, không chọn mẫu: ${Object.entries(CASES.reduce((a, c) => (a[c.event_type] = (a[c.event_type] || 0) + 1, a), {})).map(([k, n]) => `${TYPES[k]} <b>${n}</b>`).join(", ")}. Cột "Pipeline" là trạng thái pipeline sẽ gán: plausibility, trích tham số, dựng c2 trên bản đồ AV2 rồi esmini (R55, bỏ event khi lỗi). Không chạy Town05 preflight (R50). Bên phải là kịch bản c2 đúng như sản phẩm sinh ra (chỉ cửa sổ sự kiện, dải cam nhạt dưới thanh thời gian); bên trái là log cả đoạn Ego/Actor có mặt. Câu hỏi chính là <b>detector có bắt đúng tình huống không</b>. Dữ liệu từng ca tải khi mở từ thư mục <code>${INFO.payload_dir}/</code> cạnh file này.`;'''

KEYNUM = r'''function keyNum(c){
  const e = c.ev || {};
  if (c.event_type === "hard_braking") return `a<sub>min</sub> ${fmt(e.min_accel,1)} m/s², v ${fmt(e.v_start,1)}→${fmt(e.v_end,1)}, ${e.severity || ""}${e.actor_is_ego ? ", xe ghi log" : ""}`;
  if (c.event_type === "pedestrian_crossing") return `v ${fmt(e.v_ped,2)} m/s, dịch ${fmt(e.displacement,1)} m, TTC ${fmt(e.min_ttc,1)} s`;
  if (c.event_type === "oncoming_intrusion") return `sâu ${fmt(e.intrusion_depth,1)} m, đi ${fmt(e.intrusion_distance,0)} m, TTC ${fmt(e.min_ttc,1)} s, v ${fmt(e.v_actor,1)}/${fmt(e.v_other,1)}${e.junction_distance != null && e.junction_distance < 10 ? `, cách giao lộ ${fmt(e.junction_distance,0)} m` : ""}`;
  if (c.event_type === "cut_out") return `TTC ${fmt(e.min_ttc,1)} s, hở ${fmt(e.obstacle_gap,1)} m, v ego ${fmt(e.v_ego,1)} / chắn ${fmt(e.v_obstacle,1)}, dịch ${fmt(e.lateral_move,1)} m`;
  return `hở ${fmt(e.gap_at_cut_in,1)} m, TTC ${fmt(e.ttc_at_cut_in,1)} s, v ${fmt(e.v_cutter,1)}/${fmt(e.v_follower,1)}, sang ${e.side === "left" ? "trái" : "phải"}${e.follower_is_ego ? ", bị chen = AV" : ""}`;
}
const CONFLICT = {va_cham:"va chạm", nghiem_trong:"nghiêm trọng", nhe:"nhẹ", khong:"an toàn"};'''

ROWS = r'''function buildRows(){
  const tb = document.querySelector("#summary tbody"); tb.innerHTML = "";
  const frag = document.createDocumentFragment();
  CASES.forEach((c, i) => {
    const tr = document.createElement("tr"), e = c.ev || {};
    tr.dataset.i = i;
    const st = INFO.status[c.status] || c.status;
    tr.innerHTML = `<td>${i+1}</td><td>${c.id}</td><td>${TYPES[c.event_type]}</td><td class="rv"></td>
      <td>${c.status === "giu" ? st : `<span class="bad">${st}</span>`}</td>
      <td>${(c.tags||[]).map(t=>`<span class="tag ${t}">${TAGS[t]||t}</span>`).join("")}</td>
      <td>${keyNum(c)}</td><td class="num">${fmt(e.duration,1)}</td><td>${c.near_edge ? "có" : ""}</td>
      <td>${c.conflict ? CONFLICT[c.conflict] || c.conflict : ""}</td>
      <td class="num">${fmt(c.dev)}</td>`;
    tr.onclick = () => select(i); frag.appendChild(tr);
  });
  tb.appendChild(frag);
  refreshRows();
}
function refreshRows(){
  const ft = $("fType").value, fr = $("fRev").value; visible = [];
  document.querySelectorAll("#summary tbody tr").forEach(tr => {
    const i = +tr.dataset.i, c = CASES[i], r = REV[c.id];
    const cell = tr.querySelector(".rv");
    cell.innerHTML = r && r.v ? `<span class="tag v-${r.v}">${VNAME[r.v]}</span>${r.reason ? `<span class="mute">${r.reason}</span>` : ""}` : "";
    const show = (!ft || c.event_type === ft) && (!fr || (fr === "none" ? !(r && r.v) : r && r.v === fr));
    tr.style.display'''

SELECT = r'''function select(i){
  CI = i; const c = CASES[i]; WANT = c.id; playing = false; $("play").textContent = "▶ Phát";
  refreshRows();
  const row = document.querySelector(`#summary tbody tr[data-i="${i}"]`); if (row) row.scrollIntoView({block:"nearest"});
  if (PAY[c.id]) return show(c.id);
  $("chTitle").textContent = `Đang tải ${c.id}…`;
  const s = document.createElement("script"); s.src = `${INFO.payload_dir}/${c.id}.js`;
  s.onerror = () => { $("chTitle").textContent = `Không tải được ${INFO.payload_dir}/${c.id}.js (cần thư mục này cạnh file HTML)`; };
  document.head.appendChild(s);
  const ids = Object.keys(PAY); if (ids.length > 40) delete PAY[ids[0]];
}'''

EXTRA = r'''  const m = C.metrics || {}, dev = m.dev || {};
  const egoNote = {cut_in:" (xe bị chen, other_id)", hard_braking:" (xe sau bị ảnh hưởng, other_id)", pedestrian_crossing:" (xe có người đi bộ trước đầu, other_id)",
    oncoming_intrusion:" (xe đối đầu bị ảnh hưởng, other_id)", cut_out:" (xe phía sau Actor, giữ làn, other_id)"}[C.event_type] || "";
  $("extra").innerHTML = `Scene <code>${C.scene_id}</code> · event #${C.id.split("-").pop()} trong ${C.n_events_in_scene} event của scene · khung ${ev.t_start}–${ev.t_end} của log (0–109), hiển thị t = 0 tại khung ${C.frame0}.<br>
    Ego = track <code>${C.ego_track ?? "—"}</code>${egoNote}, Actor = track <code>${C.actor_track}</code>${C.obstacle_track ? `, Obstacle = track <code>${C.obstacle_track}</code>` : ""}.
    Pipeline: <b>${C.pipeline}</b>${C.plausibility && C.plausibility.length ? ` (${C.plausibility.join(", ")})` : ""}.<br>
    ${C.sim ? `esmini: xung đột ${CONFLICT[m.conflict] || m.conflict || "—"}, TTC nhỏ nhất ${fmt(m.min_ttc)} s, RMSE dọc/ngang ${fmt(m.rmse_lon)}/${fmt(m.rmse_lat)} m, lệch vị trí lớn nhất so với log ${Object.entries(dev).map(([k, v]) => `${k} ${fmt(v)} m`).join(", ") || "—"}.`
      : `<span class="mute">Kịch bản: ${C.no_sim || "không dựng"}</span>`}${C.errors && C.sim ? ` · <span class="bad">${C.errors.slice(0, 300)}</span>` : ""}`;'''

EXPORT = r'''$("export").onclick = () => {
  const cols = ["case_id","scene_id","event_index","event_type","actor_id","other_id","obstacle_id","t_start","t_end","pipeline","verdict","reason","timing","note","reviewed_at"];
  const q = v => { v = v == null ? "" : String(v); return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
  const rows = CASES.filter(c => REV[c.id]).map(c => { const r = REV[c.id] || {}, e = c.ev || {};
    return [c.id, c.scene_id, c.id.split("-").pop(), c.event_type, e.actor_id, e.other_id, e.obstacle_id, e.t_start, e.t_end, c.status, r.v, r.reason, r.timing, r.note, r.at].map(q).join(","); });
  const blob = new Blob(["﻿" + cols.join(",") + "\n" + rows.join("\n") + "\n"], {type:"text/csv"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `detector_review_all_${INFO.detector_version}.csv`; a.click();
};'''


def write_html(path: Path, rows: list[dict], info: dict, title: str | None = None, intro: str | None = None) -> None:
    title = title or f"Review detector {info['detector_version']} — mọi event 5 loại trên {info['scenes']} scene AV2"
    t = _template() if intro is None else _template().replace(INTRO, intro)
    page = (t.replace("__TITLE__", html.escape(title))
            .replace("__INFO__", json.dumps(info, ensure_ascii=False).replace("</", "<\\/"))
            .replace("__DATA__", json.dumps(rows, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")))
    path.write_text(page, encoding="utf-8")
