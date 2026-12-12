"""Đọc `.xodr` thành đa giác làn để web vẽ phát lại 2D (R56, `GET /scenarios/{id}/road`).

Hỗ trợ đúng phần mà hai bộ sinh của dự án ghi ra: hình học `line`, `arc`, `paramPoly3` (pRange `arcLength` hoặc
`normalized`), `laneOffset` và `width` bậc ba, làn trái/phải trong `laneSection`. Road có hình học khác bị bỏ qua.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

STEP_M = 1.0              # bước lấy mẫu dọc road
MAX_POINTS = 400          # số mẫu tối đa mỗi laneSection (đường thẳng mẫu dài 1 500 m)


def _f(el, key: str, default: float = 0.0) -> float:
    v = el.get(key)
    return float(v) if v not in (None, "") else default


def _poly(coef: tuple[float, float, float, float], ds: float) -> float:
    a, b, c, d = coef
    return a + b * ds + c * ds * ds + d * ds * ds * ds


def _coef(el) -> tuple[float, float, float, float]:
    return _f(el, "a"), _f(el, "b"), _f(el, "c"), _f(el, "d")


class _Geometry:
    def __init__(self, el):
        self.s, self.x, self.y, self.h, self.length = (_f(el, k) for k in ("s", "x", "y", "hdg", "length"))
        child = next(iter(el), None)
        self.kind = child.tag if child is not None else "line"
        if self.kind == "arc":
            self.k = _f(child, "curvature")
        elif self.kind == "paramPoly3":
            self.uv = [_f(child, k) for k in ("aU", "bU", "cU", "dU", "aV", "bV", "cV", "dV")]
            self.normalized = child.get("pRange", "normalized") == "normalized"
        elif self.kind != "line":
            raise ValueError(f"unsupported geometry {self.kind}")

    def at(self, s: float) -> tuple[float, float, float]:
        ds = min(max(s - self.s, 0.0), self.length)
        ch, sh = math.cos(self.h), math.sin(self.h)
        if self.kind == "line":
            return self.x + ds * ch, self.y + ds * sh, self.h
        if self.kind == "arc":
            if abs(self.k) < 1e-12:
                return self.x + ds * ch, self.y + ds * sh, self.h
            h = self.h + self.k * ds
            return self.x + (math.sin(h) - sh) / self.k, self.y + (ch - math.cos(h)) / self.k, h
        au, bu, cu, du, av, bv, cv, dv = self.uv
        p = ds / self.length if self.normalized and self.length > 0 else ds
        u = au + bu * p + cu * p * p + du * p ** 3
        v = av + bv * p + cv * p * p + dv * p ** 3
        hu = bu + 2 * cu * p + 3 * du * p * p
        hv = bv + 2 * cv * p + 3 * dv * p * p
        return self.x + u * ch - v * sh, self.y + u * sh + v * ch, self.h + math.atan2(hv, hu)


def _piecewise(items: list[tuple[float, tuple]], s: float) -> float:
    """Đa thức theo đoạn (s bắt đầu, hệ số) tại s; trước đoạn đầu dùng đoạn đầu."""
    cur = items[0]
    for it in items:
        if it[0] <= s + 1e-9:
            cur = it
    return _poly(cur[1], s - cur[0])


def road_lanes(xodr: Path | str) -> list[dict]:
    """[{road, junction, lane, type, polygon}] với polygon = mép trong (theo s tăng) + mép ngoài (ngược lại)."""
    root = ET.parse(str(xodr)).getroot()
    out = []
    for road in root.findall("road"):
        try:
            geoms = [_Geometry(g) for g in road.findall("planView/geometry")]
        except ValueError:
            continue
        if not geoms:
            continue
        length = _f(road, "length", sum(g.length for g in geoms))
        offsets = [(_f(o, "s"), _coef(o)) for o in road.findall("lanes/laneOffset")] or [(0.0, (0.0, 0.0, 0.0, 0.0))]
        sections = road.findall("lanes/laneSection")

        def ref(s: float) -> tuple[float, float, float]:
            g = geoms[0]
            for cand in geoms:
                if cand.s <= s + 1e-9:
                    g = cand
            return g.at(s)

        for i, sec in enumerate(sections):
            s0 = _f(sec, "s")
            s1 = _f(sections[i + 1], "s") if i + 1 < len(sections) else length
            if s1 - s0 <= 1e-6:
                continue
            n = int(min(max(math.ceil((s1 - s0) / STEP_M), 1), MAX_POINTS))
            ss = [s0 + (s1 - s0) * k / n for k in range(n + 1)]
            for side, sign in (("right", -1.0), ("left", 1.0)):
                lanes = sorted(sec.findall(f"{side}/lane"), key=lambda ln: abs(int(ln.get("id", "0"))))
                inner = [_piecewise(offsets, s) for s in ss]
                for ln in lanes:
                    widths = [(s0 + _f(w, "sOffset"), _coef(w)) for w in ln.findall("width")] or [(s0, (0.0, 0.0, 0.0, 0.0))]
                    outer = [t + sign * _piecewise(widths, s) for t, s in zip(inner, ss)]
                    edge_in, edge_out = [], []
                    for s, ti, to in zip(ss, inner, outer):
                        x, y, h = ref(s)
                        nx, ny = -math.sin(h), math.cos(h)
                        edge_in.append([round(x + ti * nx, 2), round(y + ti * ny, 2)])
                        edge_out.append([round(x + to * nx, 2), round(y + to * ny, 2)])
                    out.append(dict(road=road.get("id"), junction=road.get("junction", "-1"), lane=int(ln.get("id")),
                                    type=ln.get("type", "driving"), polygon=edge_in + edge_out[::-1]))
                    inner = outer
    return out
