"""Trang review riêng cho người đi bộ (detector hiện tại so với bản trước), vài chục ca, không quét cả 5 loại.

    python ped_review.py <scan.json> [số ca giữ = 30] [số ca bị bỏ = 20] [số ca mới = 10] [số tiến trình = 8]
                         [--include=<tiền tố scene>,...] [--baseline=<tên bản old, vd. 4.2.0>]

`scan.json`: {scene_id: {"old": [event...], "new": [event...]}} từ quét chỉ detector người đi bộ (event của bản
trước và bản hiện tại). Chọn ngẫu nhiên (seed 24) trong ba nhóm: event còn giữ, event bản trước có mà bản hiện tại bỏ,
event mới (bản hiện tại có, bản trước không). Mỗi ca dựng c2 + esmini đúng như pipeline (`detector_review_all.one_event`)
và vẽ bằng chứng theo đường đi thực tế của xe (R61).
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import detector_review_all as dra
import numpy as np
from common import DATA_DIR, OUT_DIR
from scenariominer.pipeline_core import DETECTOR_VERSION, detect
from scenariominer.pipeline_core.cutin_path import _project_many
from scenariominer.pipeline_core.logical import series

CFG = detect.DETECTOR_CFG
TAG = f"ped_v{DETECTOR_VERSION.rsplit('.', 1)[0]}"
GROUP_TAG = {"keep": "giu_ca_hai_ban", "drop": "bo_o_ban_moi", "new": "moi_o_ban_moi"}
BASELINE = "bản trước"     # tên bản `old` trong scan.json (đặt bằng --baseline=)


def evidence_ped_path(trk, mp, ev, f0, f1):
    """Bằng chứng R61: người đi bộ chiếu lên đường đi thực tế của xe (s dọc, d ngang, trái +)."""
    vt = series(trk, ev["other_id"], 0, 10 ** 6)
    p = series(trk, ev["actor_id"], 0, 10 ** 6)
    vx, vy = detect._smooth_vel(p.reset_index(drop=True))
    p = p.assign(svx=vx, svy=vy).loc[f0:f1]
    dims = CFG["VEH_DIMS"]
    veh_len, veh_wid = dims.get(vt.object_type.iloc[0], dims["vehicle"])
    path, scum, s_v = detect.vehicle_path(vt.reset_index(), CFG, mp)
    sv_of = dict(zip(vt.index.values.astype(int), s_v))
    v_of = dict(zip(vt.index.values.astype(int), vt.speed_rep.values))
    n = len(p)
    gap, lat, lat_at, ttc, ang, vv, vnet, act = (np.full(n, np.nan) for _ in range(8))
    fv, xy_v, w_ = vt.index.values.astype(int), vt[["x", "y"]].to_numpy(float), CFG["PED_VEH_NET_WIN"]
    lo_, hi_ = np.searchsorted(fv, fv - w_), np.searchsorted(fv, fv + w_, side="right") - 1
    vnet_all = np.hypot(*(xy_v[hi_] - xy_v[lo_]).T) / (np.maximum(fv[hi_] - fv[lo_], 1) * CFG["DT"])
    vnet_of = dict(zip(fv, vnet_all))
    run_ok = np.concatenate([[0], np.cumsum(vnet_all >= CFG["PED_VEH_V_MIN"])])
    act_all = (run_ok[np.searchsorted(fv, fv + CFG["PED_ACTIVE_WIN"], side="right")]
               - run_ok[np.searchsorted(fv, fv - CFG["PED_ACTIVE_WIN"])]) > 0
    act_of = dict(zip(fv, act_all))
    k = np.array([i for i, f in enumerate(p.index.values) if int(f) in sv_of], int)
    r = CFG["PED_RADIUS"]
    if len(k):
        fr = p.index.values[k].astype(int)
        sv = np.array([sv_of[f] for f in fr])
        a = p.iloc[k]
        s, d, tg = _project_many(path, scum, a[["x", "y"]].to_numpy(float), sv - veh_len, sv + CFG["PED_PATH_AHEAD"])
        c, sn = np.cos(tg), np.sin(tg)
        u, w = a.svx.values * c + a.svy.values * sn, -a.svx.values * sn + a.svy.values * c
        g_ = s - sv - veh_len / 2 - r
        v_ = np.array([v_of[f] for f in fr])
        clos = v_ - u
        with np.errstate(divide="ignore", invalid="ignore"):
            t_ = np.where((g_ >= 0) & (clos > 0.1), np.maximum(g_, 0) / clos, np.nan)
        gap[k], lat[k], ttc[k], vv[k] = g_, d, t_, v_
        vnet[k] = [vnet_of[f] for f in fr]
        act[k] = [act_of[f] for f in fr]
        lat_at[k] = d + w * np.nan_to_num(t_)
        ang[k] = np.degrees(np.arctan2(np.abs(w), np.abs(u)))
        mw = np.full(n, np.nan)
        mw[k] = np.abs(w) * CFG["PED_TIME_MARGIN"]
    else:
        mw = np.full(n, np.nan)
    hw = veh_wid / 2 + CFG["PED_CORRIDOR_MARGIN"] + r
    he = veh_wid / 2 + CFG["PED_ENTRY_MARGIN"] + r
    sp = p.speed_rep.to_numpy(float)
    with np.errstate(invalid="ignore"):
        moving = (sp >= CFG["PED_MIN_SPEED"]) & (sp <= CFG["PED_MAX_SPEED"])
        car_moving = (vv >= CFG["PED_VEH_V_MIN"]) & (vnet >= CFG["PED_VEH_V_MIN"])
        near = (gap >= 0) & (gap <= CFG["PED_MAX_GAP"])
        ttc_ok = ttc <= CFG["PED_TTC"]
        arrive = np.abs(lat_at) <= hw + mw
        cross = ang > CFG["PED_CROSS_ANGLE"]
        entry = (gap >= 0) & (np.abs(lat) <= he)
        active = act == 1
        pass_lim = np.clip(vnet * CFG["PED_TTC"], CFG["PED_PASS_GAP_MIN"], CFG["PED_PASS_GAP_MAX"])
        passing = (gap >= 0) & (gap <= pass_lim) & (np.abs(lat) <= veh_wid / 2 + r) & cross
        conflict = moving & active & ((car_moving & near & ttc_ok & arrive & cross) | passing)
    return dict(
        t=dra._times(p.index.values, f0), left_label="ngang so với đường đi của xe (m, trái +)", right_label="TTC (s) / khoảng hở ÷ 5",
        series=[dict(name="ngang hiện tại", color="#7c3aed", y=dra._r(lat), axis="l"),
                dict(name="ngang lúc đầu xe tới (dự đoán)", color="#dc2626", y=dra._r(lat_at), axis="l", dash=True),
                dict(name=f"TTC tới xe {ev['other_id']}", color="#16a34a", y=dra._r(np.clip(ttc, 0, 8)), axis="r"),
                dict(name="khoảng hở đầu xe ÷ 5 (m)", color="#0891b2", y=dra._r(np.clip(gap / 5, -1, 8)), axis="r", dash=True)],
        hlines=[dict(y=hw, axis="l", label=f"hành lang ±{hw:.2f}"), dict(y=-hw, axis="l", label=""),
                dict(y=veh_wid / 2 + r, axis="l", label=f"dải thân xe ±{veh_wid / 2 + r:.2f}"), dict(y=-veh_wid / 2 - r, axis="l", label=""),
                dict(y=he, axis="l", label=f"thân xe ±{he:.2f}"), dict(y=-he, axis="l", label=""),
                dict(y=CFG["PED_TTC"], axis="r", label=f"{CFG['PED_TTC']} s")],
        flags=[dict(name="người đi 0,5–3 m/s", color="#7c3aed", on=moving.tolist()),
               dict(name="xe chạy ≥ 2 m/s (đo + dịch thật ±0,5 s)", color="#2563eb", on=car_moving.tolist()),
               dict(name=f"hở 0–{CFG['PED_MAX_GAP']:.0f} m", color="#0891b2", on=near.tolist()),
               dict(name="TTC ≤ 3 s", color="#16a34a", on=ttc_ok.tolist()),
               dict(name="lúc xe tới ở trong hành lang", color="#dc2626", on=arrive.tolist()),
               dict(name="băng ngang > 45°", color="#9ca3af", on=cross.tolist()),
               dict(name="R62: xe tham gia giao thông (chạy thật trong ±5 s)", color="#1e40af", on=active.tolist()),
               dict(name=f"R62: băng qua dải thân xe, hở ≤ v×{CFG['PED_TTC']:.0f} s trong [{CFG['PED_PASS_GAP_MIN']:.0f}; {CFG['PED_PASS_GAP_MAX']:.0f}] m", color="#b45309", on=passing.tolist()),
               dict(name="⇒ xung đột (TTC hoặc băng qua)", color="#111827", on=conflict.tolist()),
               dict(name="đang ở trên đường xe đi, trước đầu xe", color="#ea580c", on=entry.tolist())],
        note=(f"R61: tọa độ theo đường đi thực tế của xe {ev['other_id']} trong log (nối {CFG['PED_PATH_EXT']:.0f} m hai đầu; cuối track theo tâm làn bản đồ), "
              f"không theo hướng thân xe tức thời. Xung đột: người đi {CFG['PED_MIN_SPEED']}–{CFG['PED_MAX_SPEED']} m/s, xe ≥ "
              f"{CFG['PED_VEH_V_MIN']} m/s, khoảng hở đầu xe 0–{CFG['PED_MAX_GAP']:.0f} m, TTC ≤ {CFG['PED_TTC']} s, lúc xe tới ở trong "
              f"hành lang ±{hw:.2f} m (nới quãng đi {CFG['PED_TIME_MARGIN']} s), lệch hướng đường đi > {CFG['PED_CROSS_ANGLE']:.0f}°. "
              f"Event cần thêm: có lúc ở trên lòng đường (R60) và có lúc ở trên đường xe sẽ đi, trước đầu xe, lệch ngang ≤ "
              f"±{he:.2f} m (dải cam) trong {CFG['PED_ENTRY_PRE'] / 10:.0f} s trước tới {CFG['PED_ENTRY_POST'] / 10:.0f} s sau đoạn xung đột. "
              f"R62 ({DETECTOR_VERSION}): thêm frame người băng qua dải thân xe (±{veh_wid / 2 + r:.2f} m) phía trước đầu xe, khoảng hở ≤ tốc độ xe × "
              f"{CFG['PED_TTC']:.0f} s kẹp trong [{CFG['PED_PASS_GAP_MIN']:.0f}; {CFG['PED_PASS_GAP_MAX']:.0f}] m, không cần TTC (xe dừng nhường), với xe có lúc chạy thật "
              f"trong ±{CFG['PED_ACTIVE_WIN'] / 10:.0f} s. TTC cắt ở 8 s."))


def _evidence(trk, mp, ev, f0, f1):
    try:
        return evidence_ped_path(trk, mp, ev, f0, f1)
    except Exception as exc:
        return dict(error=f"{type(exc).__name__}: {exc}")


def one(job):
    sid, idx, ev, group = job
    try:
        sdir = DATA_DIR / sid
        df, m = detect.load_scenario(sdir)
        origin = detect.get_origin(df)
        sr = detect.process_scenario(sdir, event_types=())
        ev = dict(ev, scenario_id=sid, city=sr.city)
        row = dra.one_event(sid, idx, ev, sr.trk, sr.mp, m, origin, None)
        extra = []
        if group != "drop":
            ttc = ev.get("min_ttc")
            extra.append("r62_bang_qua" if ttc is None or ttc > CFG["PED_TTC"] else "co_ttc")
        row["tags"] = [GROUP_TAG[group]] + extra + row.get("tags", [])
        pj = dra.OUT_SUB / f"{row['id']}.js"
        txt = pj.read_text(encoding="utf-8")
        head, body = txt.split(",", 1)
        payload = json.loads(body[: -2])
        payload["tags"] = row["tags"]
        payload["group"] = group
        if group == "drop":       # ca bản mới bỏ: cột Pipeline không được ghi "giữ" (chỉ là c2 dựng được để xem)
            payload["pipeline"] = f"{DETECTOR_VERSION} KHÔNG bắt ca này (chỉ bản trước bắt); kịch bản c2 dựng để xem: {payload['pipeline']}"
            row["status"] = payload["status"] = "khong_bat"
        else:
            payload["pipeline"] = f"{DETECTOR_VERSION} bắt; {payload['pipeline']}"
        pj.write_text(f"{head},{json.dumps(payload, separators=(',', ':'), allow_nan=False)});", encoding="utf-8")
        return row
    except Exception as exc:
        return dict(id=f"{sid[:8]}-{group[0]}{idx}", scene_id=sid, event_type="pedestrian_crossing", status="loi_script",
                    error=f"{type(exc).__name__}: {exc}"[:300], tags=[GROUP_TAG[group]], ev={})


def _same(a, b):
    return a["actor_id"] == b["actor_id"] and a["t_start"] <= b["t_end"] and b["t_start"] <= a["t_end"]


def pick(scan, n_keep, n_drop, n_new, include=()):
    """Mã ca: `<8 ký tự scene>-<j>` = event thứ j (đếm từ 0) của bản hiện tại trong scene; `-bo<j>` = event thứ j của bản
    trước trong scene, bản hiện tại bỏ. Scene có tiền tố trong `include` luôn được đưa vào (mọi event)."""
    keep, drop, new = [], [], []
    for sid, r in sorted(scan.items()):
        for j, e in enumerate(r["new"]):
            g = "keep" if any(_same(e, o) for o in r["old"]) else "new"
            (keep if g == "keep" else new).append((sid, j, e, g))
        for j, e in enumerate(r["old"]):
            if not any(_same(e, o) for o in r["new"]):
                drop.append((sid, f"bo{j}", e, "drop"))
    rnd = random.Random(24)
    out = []
    for lst, n in ((keep, n_keep), (drop, n_drop), (new, n_new)):
        out += rnd.sample(lst, min(n, len(lst)))
    seen = {(x[0], x[1]) for x in out}
    out += [x for x in keep + drop + new if x[0][:8] in include and (x[0], x[1]) not in seen]
    return out, dict(keep=len(keep), drop=len(drop), new=len(new))


def main(scan_file, n_keep=30, n_drop=20, n_new=10, procs=8, include=()):
    from detector_viewer_all import write_html

    dra.OUT_SUB = OUT_DIR / f"detector_review_{TAG}"
    dra.TMP_DIR = OUT_DIR / "_tmp_review_ped"
    dra.evidence = _evidence
    html_file = OUT_DIR / f"detector_review_{TAG}.html"
    dra.OUT_SUB.mkdir(parents=True, exist_ok=True)
    dra.TMP_DIR.mkdir(parents=True, exist_ok=True)
    for old in dra.OUT_SUB.glob("*.js"):          # dữ liệu ca của lần sinh trước (mã ca có thể đổi)
        old.unlink()
    scan = json.loads(Path(scan_file).read_text(encoding="utf-8"))
    jobs, totals = pick(scan, n_keep, n_drop, n_new, include)
    t0 = time.time()
    with Pool(procs, initializer=_init, initargs=(str(dra.OUT_SUB), str(dra.TMP_DIR))) as pool:
        rows = list(pool.imap(one, jobs))
    order = {"giu_ca_hai_ban": 0, "moi_o_ban_moi": 1, "bo_o_ban_moi": 2}
    rows.sort(key=lambda x: (order[x["tags"][0]], x["scene_id"]))
    info = dict(detector_version=DETECTOR_VERSION, scenes=len(scan), scene_errors=0, config=detect.config_snapshot(),
                seconds=round(time.time() - t0), data_dir=str(DATA_DIR), payload_dir=dra.OUT_SUB.name,
                status=dict(dra.STATUS, khong_bat=f"{DETECTOR_VERSION} KHÔNG bắt (chỉ bản trước)"), baseline=BASELINE,
                totals=totals, include=list(include))
    write_html(html_file, rows, info, title=(
        f"Review người đi bộ — detector {DETECTOR_VERSION} so với bản trước, {len(rows)} ca chọn từ {len(scan)} scene"),
        intro=INTRO)
    page = html_file.read_text(encoding="utf-8")       # ghi chú review lưu riêng theo mẫu ca (mã ca đổi giữa các lần)
    key = "const KEY = `detector_review_all_${INFO.detector_version}`;"
    assert page.count(key) == 1
    tag = hashlib.sha1(",".join(sorted(r["id"] for r in rows)).encode()).hexdigest()[:8]   # cùng mẫu ca -> cùng chỗ lưu
    html_file.write_text(page.replace(key, f"const KEY = `detector_review_ped_${{INFO.detector_version}}_{tag}`;"),
                         encoding="utf-8")
    print("→", html_file, len(rows), "ca", totals, f"{time.time() - t0:.0f} s")


def _init(out_sub, tmp):
    dra.OUT_SUB, dra.TMP_DIR = Path(out_sub), Path(tmp)
    dra.evidence = _evidence
    tempfile.tempdir = tmp
    import os
    os.environ["TMP"] = os.environ["TEMP"] = tmp


INTRO = r'''$("intro").innerHTML = `Người đi bộ, detector ${INFO.detector_version} so với ${INFO.baseline}, quét ${INFO.scenes} scene AV2. Luật: R61 (tọa độ theo đường đi thực tế của xe, người phải bước vào đường xe đi trước đầu xe), R62 (thêm người băng qua dải thân xe ngay trước đầu xe, khoảng hở ≤ tốc độ xe × 3 s trong [${INFO.config.PED_PASS_GAP_MIN}; ${INFO.config.PED_PASS_GAP_MAX}] m, không cần TTC: bắt cả xe dừng nhường trước vạch; nhánh TTC hở ≤ ${INFO.config.PED_MAX_GAP} m). Toàn bộ: cả hai bản bắt <b>${INFO.totals.keep}</b>, ${INFO.detector_version} bỏ <b>${INFO.totals.drop}</b>, chỉ ${INFO.detector_version} có <b>${INFO.totals.new}</b>. Trang này chọn ngẫu nhiên (seed 24) một phần mỗi nhóm, nhóm ở cột "Hình học": <span class="tag">giu_ca_hai_ban</span> và <span class="tag">moi_o_ban_moi</span> là ca <b>${INFO.detector_version} bắt</b> (xếp trước; thêm tag <span class="tag">r62_bang_qua</span> khi chỉ nhánh băng qua bắt, không có TTC ≤ 3 s, hoặc <span class="tag">co_ttc</span>); <span class="tag">bo_o_ban_moi</span> là ca <b>${INFO.detector_version} KHÔNG bắt</b>, chỉ ${INFO.baseline} bắt (xếp cuối, cột Pipeline ghi "KHÔNG bắt"). Mã ca: <code>&lt;scene&gt;-N</code> là event thứ N (đếm từ 0) của ${INFO.detector_version} trong scene đó; <code>&lt;scene&gt;-boN</code> là event thứ N của ${INFO.baseline} mà ${INFO.detector_version} bỏ (cùng mã với trang review trước). ${INFO.include && INFO.include.length ? `Luôn có mọi event của scene ${INFO.include.join(", ")} (ca đã nêu khi review). ` : ""}Ca bị bỏ vẫn dựng c2 + esmini như pipeline để xem. Biểu đồ dưới là số đo theo luật mới, kể cả với ca bị bỏ. Dữ liệu từng ca ở <code>${INFO.payload_dir}/</code>.`;'''


if __name__ == "__main__":
    inc = [x.split("=", 1)[1].split(",") for x in sys.argv[1:] if x.startswith("--include=")]
    base = [x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--baseline=")]
    BASELINE = base[0] if base else "bản trước"
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(a[0], *(int(x) for x in a[1:]), include=tuple(inc[0]) if inc else ())
