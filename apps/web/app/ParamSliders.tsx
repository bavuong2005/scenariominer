"use client";
import type { CSSProperties } from "react";

/** Bảng tham số dạng thanh trượt (R52): Min/Max hai đầu trong khoảng V1, Giá trị tạo trong Min/Max. */

export type SliderParameter = {
  key: string;
  label: string;
  unit: string;
  observed: number;
  range_min: number | string;
  range_max: number | string;
  allowed_min?: number;
  allowed_max?: number;
};

const num = (value: number | string | undefined, fallback: number) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
};

/** Khoảng của thanh: khoảng V1 cho phép, nới để luôn chứa Min/Max đang nhập và giá trị log. */
export function trackBounds(p: SliderParameter): [number, number] {
  const lo = num(p.range_min, p.observed), hi = num(p.range_max, p.observed);
  let a = Math.min(p.allowed_min ?? Math.min(lo, p.observed), lo, p.observed);
  let b = Math.max(p.allowed_max ?? Math.max(hi, p.observed * 2, p.observed + 1), hi, p.observed);
  if (b - a < 1e-9) { a -= 1; b += 1; }
  return [a, b];
}

export function stepFor(lo: number, hi: number) {
  const span = Math.abs(hi - lo);
  const raw = span / 200;
  const pow = 10 ** Math.floor(Math.log10(raw || 1));
  return [1, 2, 5, 10].map(m => m * pow).find(s => s >= raw) ?? raw;
}

// R63: 1 chữ số cho m và m/s, 2 chữ số cho s và gia tốc.
const digitsFor = (unit: string) => unit === "m" || unit === "m/s" ? 1 : 2;

export function fmtValue(value: number, unit: string) {
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: digitsFor(unit) }).format(value);
}

/** Ô nhập: số đã lưu hiện làm tròn; chuỗi người dùng đang gõ giữ nguyên. Giá trị lưu không đổi nếu không sửa. */
function shown(value: number | string | undefined | null, unit: string) {
  if (typeof value !== "number" || !Number.isFinite(value)) return String(value ?? "");
  const k = 10 ** digitsFor(unit);
  return String(Math.round(value * k) / k);
}

const pct = (v: number, lo: number, hi: number) => `${Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100))}%`;

export default function ParamSliders({
  scenarioId,
  parameters,
  errors,
  canEditRange,
  adjustable,
  variantValues,
  canEditValue,
  onRange,
  onValue,
  fixedValues,
}: {
  scenarioId: string;
  parameters: SliderParameter[];
  errors: Record<string, string>;
  canEditRange: boolean;
  adjustable: Set<string>;
  variantValues: Record<string, string>;
  canEditValue: boolean;
  onRange: (key: string, field: "range_min" | "range_max", value: string) => void;
  onValue: (key: string, value: string) => void;
  /** Kịch bản đã sinh: hiện giá trị đã dùng, chỉ đọc, thay cho thanh Giá trị tạo. */
  fixedValues?: Record<string, number>;
}) {
  return <div className="param-list">
    {parameters.map(p => {
      const [lo, hi] = trackBounds(p);
      const step = stepFor(lo, hi);
      const min = num(p.range_min, lo), max = num(p.range_max, hi);
      const value = num(variantValues[p.key], p.observed);
      const id = `${scenarioId}-${p.key}`;
      const error = errors[p.key];
      const band = { "--band-from": pct(Math.min(min, max), lo, hi), "--band-to": pct(Math.max(min, max), lo, hi), "--log": pct(p.observed, lo, hi) } as CSSProperties;
      const canValue = adjustable.has(p.key);
      return <div className={`param-row ${error ? "has-error" : ""}`} key={p.key}>
        <div className="param-head">
          <div>
            <b>{p.label}</b>
            <small><code>{p.key}</code>{p.allowed_max != null && <> · cho phép {fmtValue(p.allowed_min ?? 0, p.unit)}–{fmtValue(p.allowed_max, p.unit)} {p.unit}</>}</small>
          </div>
          <span className="param-log" title="Giá trị đo trong log gốc, chỉ đọc">Log <b>{fmtValue(p.observed, p.unit)}</b> {p.unit}</span>
        </div>

        <div className="param-range">
          <span className="param-caption">Khoảng Min–Max</span>
          <div className="dual-slider" style={band}>
            <span className="dual-track" aria-hidden="true"><i className="dual-band" /><i className="dual-log" /></span>
            <label className="sr-only" htmlFor={`${id}-min-slider`}>Min {p.label}</label>
            <input id={`${id}-min-slider`} type="range" min={lo} max={hi} step={step} value={Math.min(min, max)} disabled={!canEditRange}
              onChange={e => onRange(p.key, "range_min", String(Math.min(Number(e.target.value), max)))} />
            <label className="sr-only" htmlFor={`${id}-max-slider`}>Max {p.label}</label>
            <input id={`${id}-max-slider`} type="range" min={lo} max={hi} step={step} value={Math.max(min, max)} disabled={!canEditRange}
              onChange={e => onRange(p.key, "range_max", String(Math.max(Number(e.target.value), min)))} />
          </div>
          <div className="param-numbers">
            <label><span>Min</span><input type="number" step="any" aria-invalid={!!error} aria-label={`Min ${p.label} (${p.unit})`} value={shown(p.range_min, p.unit)} disabled={!canEditRange} onChange={e => onRange(p.key, "range_min", e.target.value)} /></label>
            <label><span>Max</span><input type="number" step="any" aria-invalid={!!error} aria-label={`Max ${p.label} (${p.unit})`} value={shown(p.range_max, p.unit)} disabled={!canEditRange} onChange={e => onRange(p.key, "range_max", e.target.value)} /></label>
            <em>{p.unit}</em>
          </div>
        </div>

        {fixedValues ? <div className="param-value is-derived"><span className="param-caption">Giá trị đã sinh</span>
          {p.key in fixedValues ? <span className="param-fixed"><b>{fmtValue(fixedValues[p.key], p.unit)}</b> {p.unit}</span> : <span className="muted">Giữ giá trị log</span>}</div>
        : canValue ? <div className="param-value">
          <span className="param-caption">Giá trị tạo</span>
          <div className="single-slider" style={{ "--fill": pct(value, min, max) } as CSSProperties}>
            <label className="sr-only" htmlFor={`${id}-value-slider`}>Giá trị tạo {p.label}</label>
            <input id={`${id}-value-slider`} type="range" min={Math.min(min, max)} max={Math.max(min, max)} step={stepFor(min, max)} value={value} disabled={!canEditValue}
              onChange={e => onValue(p.key, e.target.value)} />
          </div>
          <div className="param-numbers">
            <label><span className="sr-only">Giá trị tạo</span><input type="number" step="any" aria-label={`Giá trị tạo ${p.label} (${p.unit})`} value={variantValues[p.key] ?? String(p.observed)} disabled={!canEditValue} onChange={e => onValue(p.key, e.target.value)} /></label>
            <em>{p.unit}</em>
          </div>
        </div> : <div className="param-value is-derived"><span className="param-caption">Giá trị tạo</span><span className="muted">Tính lại sau khi chạy esmini</span></div>}

        {error && <small className="parameter-inline-error" role="alert">{error}</small>}
      </div>;
    })}
  </div>;
}
