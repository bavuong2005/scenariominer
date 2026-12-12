import { useEffect, useState } from "react";

/** Chế độ Nâng cao (R47, R52): câu yêu cầu → ràng buộc → xem trước → gợi ý theo đề xuất để engineer tick. */

type Constraint = { quantity: string; min: number | null; max: number | null };
type RangeChange = { key: string; current_min: number; current_max: number; min: number; max: number };
type Bin = { from: number; to: number; count: number };
type BatchPreview = {
  batch_size: number;
  sampled: number;
  feasible_count: number;
  yield: number;
  enough: boolean;
  rejected_by_reason: Record<string, number>;
  kept_ranges: Record<string, [number, number]>;
  target: string | null;
  distribution: Bin[];
};
export type AssistRecord = {
  id: string;
  status: string;
  error_code: string | null;
  model: string | null;
  prompt_text: string;
  latency_ms: number;
  created_at: string | null;
  proposal: {
    constraints: Constraint[];
    relax?: string[];
    search_ranges: { key: string; min: number; max: number }[];
    range_changes: RangeChange[];
    batch_preview: BatchPreview;
    explanation: string;
  } | null;
  validation: { errors?: string[]; warnings?: string[]; unverified_numbers?: string[]; batch_preview?: BatchPreview | null } | null;
};
type Param = { key: string; label: string; unit: string };

const DERIVED: Record<string, [string, string]> = {
  min_ttc: ["TTC nhỏ nhất", "s"],
  gap_at_lc_start: ["Khoảng hở lúc bắt đầu chen", "m"],
  ttc_at_lc_start: ["TTC lúc bắt đầu chen", "s"],
  min_gap: ["Khoảng hở nhỏ nhất", "m"],
  brake_decel: ["Gia tốc phanh", "m/s²"],
  gap_at_brake_start: ["Khoảng hở lúc bắt đầu phanh", "m"],
  ttc_at_brake_start: ["TTC lúc bắt đầu phanh", "s"],
  ttc_at_entry: ["TTC lúc người đi bộ vào làn", "s"],
  closest_distance: ["Khoảng cách gần nhất", "m"],
  ped_speed_max: ["Tốc độ lớn nhất của người đi bộ", "m/s"],
};
const RELAX_LABELS: Record<string, string> = {
  ACTOR_NOT_AHEAD: "xe kia phải ở phía trước",
  EGO_TOO_SLOW: "ego chạy ít nhất 2 m/s",
  NOT_CUT_IN_THW: "THW ≤ 2 s khi xe chen vào làn",
  NOT_HARD_BRAKING: "phanh đủ mức phanh gấp",
};
const REJECT_LABELS: Record<string, string> = {
  CONSTRAINT: "không thỏa ràng buộc",
  CONCRETE_INVALID: "vi phạm V2 / policy",
  PROFILE_ACCEL_EXCEEDED: "gia tốc vượt giới hạn",
  PED_SPEED_EXCEEDED: "người đi bộ quá 3 m/s",
  OUT_OF_RANGE: "ngoài Min/Max",
  ...Object.fromEntries(Object.entries(RELAX_LABELS).map(([k, v]) => [k, `trái điều kiện: ${v}`])),
};
const ERRORS: Record<string, string> = {
  LLM_UNAVAILABLE: "Máy chủ chưa cấu hình khóa Claude API (ANTHROPIC_API_KEY).",
  LLM_TIMEOUT: "Trợ lý trả lời quá 45 giây. Thử lại với câu ngắn hơn.",
  LLM_ERROR: "Claude API báo lỗi hoặc từ chối yêu cầu. Thử lại sau.",
  LLM_OUTPUT_INVALID: "Trợ lý trả kết quả không hợp lệ (đại lượng hoặc khoảng sai). Thử diễn đạt lại.",
  NO_FEASIBLE_POINT: "Không có tổ hợp nào đạt yêu cầu, kể cả sau khi nới. Xem lý do bị loại bên dưới.",
};
const EXAMPLES: Record<string, string[]> = {
  cut_in: ["Cut-in gắt hơn, xe chen vào sát hơn khi ego đang chạy nhanh",
    "Các ca xung đột nhẹ, TTC lúc chen 1,5–3 s",
    "Tạo các ca ego vượt lên trước khi xe chen kịp chen"],
  hard_braking: ["Xe trước phanh khẩn cấp, ego bám sát gần như đâm",
    "Phanh gấp nhưng chưa nguy hiểm, TTC nhỏ nhất trên 3 s"],
  pedestrian_crossing: ["Người đi bộ băng qua sát đầu xe, TTC lúc vào làn 1–2 s",
    "Người đi bộ đi chậm, xe tới không kịp phản ứng"],
};

const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2)).replace(".", ",");

function describe(c: Constraint, params: Param[]) {
  const p = params.find(x => x.key === c.quantity);
  const [label, unit] = p ? [p.label, p.unit] : DERIVED[c.quantity] ?? [c.quantity, ""];
  const range = c.min != null && c.max != null ? `${fmt(c.min)}–${fmt(c.max)}`
    : c.min != null ? `≥ ${fmt(c.min)}` : `≤ ${fmt(c.max as number)}`;
  return `${label} ${range} ${unit}`.trim();
}

export default function ParameterAssistPanel({
  scenario,
  params,
  canEdit,
  isDirty,
  onAsk,
  onHistory,
  onFillRanges,
  onSuggest,
  suggesting,
}: {
  scenario: { id: string; event_type: string; status: string; is_mock?: boolean };
  params: Param[];
  canEdit: boolean;
  isDirty: boolean;
  onAsk: (prompt: string) => Promise<AssistRecord>;
  onHistory: () => Promise<AssistRecord[]>;
  onFillRanges: (changes: RangeChange[]) => void;
  onSuggest: (count: number, constraints: Constraint[], relax: string[]) => Promise<void>;
  suggesting: boolean;
}) {
  const [prompt, setPrompt] = useState("");
  const [asking, setAsking] = useState(false);
  const [record, setRecord] = useState<AssistRecord | null>(null);
  const [history, setHistory] = useState<AssistRecord[]>([]);
  const [error, setError] = useState("");
  const [count, setCount] = useState(10);
  const usable = canEdit && scenario.status === "draft" && !scenario.is_mock;

  useEffect(() => {
    let active = true;
    setRecord(null); setError(""); setPrompt("");
    onHistory().then(rows => { if (active) { setHistory(rows); setRecord(rows[0] ?? null); } }).catch(() => undefined);
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scenario.id]);

  async function ask() {
    const text = prompt.trim();
    if (!text || asking) return;
    setAsking(true); setError("");
    try {
      const rec = await onAsk(text);
      setRecord(rec);
      setHistory(current => [rec, ...current.filter(x => x.id !== rec.id)].slice(0, 20));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setAsking(false);
    }
  }

  const proposal = record?.proposal ?? null;
  const preview = proposal?.batch_preview ?? record?.validation?.batch_preview ?? null;
  const maxBin = Math.max(1, ...(preview?.distribution ?? []).map(b => b.count));
  const examples = EXAMPLES[scenario.event_type] ?? [];

  return <section className="assist-panel" aria-label="Trợ lý tham số">
    {usable ? <>
      <label className="sr-only" htmlFor={`assist-${scenario.id}`}>Yêu cầu cho trợ lý</label>
      <textarea id={`assist-${scenario.id}`} className="assist-input" rows={2} maxLength={500}
        placeholder="Ví dụ: cut-in gắt hơn, xe chen vào sát hơn khi ego đang chạy nhanh"
        value={prompt} disabled={asking} onChange={e => setPrompt(e.target.value)}
        onKeyDown={e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) void ask(); }} />
      <div className="assist-row">
        <div className="assist-examples">
          {examples.map(text => <button key={text} type="button" className="assist-chip" disabled={asking}
            onClick={() => setPrompt(text)}>{text}</button>)}
        </div>
        <span className="muted">{prompt.length}/500</span>
        <button className="primary" type="button" disabled={!prompt.trim() || asking} onClick={() => void ask()}>
          {asking && <span className="spinner" aria-hidden="true" />}
          {asking ? "Đang phân tích (~20 s)…" : "Hỏi trợ lý"}
        </button>
      </div>
    </> : <p className="muted">{scenario.is_mock ? "Run demo không có dữ liệu logic để gợi ý tham số."
      : !canEdit ? "Chỉ kỹ sư kịch bản và admin hỏi được trợ lý." : "Chỉ gợi ý tham số cho kịch bản Bản nháp."}</p>}

    {error && <p className="error" role="alert">{error}</p>}

    {record && <div className="assist-result" aria-live="polite">
      <p className="assist-question">“{record.prompt_text}”<small>{record.model ?? "—"} · {(record.latency_ms / 1000).toFixed(0)} s</small></p>
      {record.error_code && <p className="error" role="alert">{ERRORS[record.error_code] ?? record.error_code}</p>}
      {record.validation?.errors?.length ? <ul className="assist-errors">{record.validation.errors.map((x, i) => <li key={i}>{x}</li>)}</ul> : null}

      {proposal && <>
        <div className="assist-explanation">
          <small>AI giải thích · đối chiếu với số liệu bên dưới</small>
          <p>{proposal.explanation}</p>
          {!!record.validation?.unverified_numbers?.length && <p className="assist-warn">Số không tìm thấy trong kết quả tính: {record.validation.unverified_numbers.join(", ")}</p>}
        </div>
        <div className="assist-block">
          <b>Ràng buộc áp vào lô</b>
          <div className="assist-tags">{proposal.constraints.map((c, i) => <span key={i} className="assist-tag">{describe(c, params)}</span>)}</div>
          {!!proposal.relax?.length && <div className="assist-tags">{proposal.relax.map(code => <span key={code} className="assist-tag is-relax">Bỏ điều kiện: {RELAX_LABELS[code] ?? code}</span>)}</div>}
        </div>
        {!!proposal.range_changes.length && <div className="assist-block">
          <b>Đề xuất nới Min/Max</b>
          <ul className="assist-list">{proposal.range_changes.map(r => {
            const p = params.find(x => x.key === r.key);
            return <li key={r.key}>{p?.label ?? r.key}: {fmt(r.current_min)}–{fmt(r.current_max)} → <b>{fmt(r.min)}–{fmt(r.max)}</b> {p?.unit}</li>;
          })}</ul>
          {usable && <button className="secondary" type="button" onClick={() => onFillRanges(proposal.range_changes)}>Điền vào cột Min/Max</button>}
        </div>}
      </>}

      {preview && <div className="assist-block">
        <b>Xem trước lô (mô hình nhanh)</b>
        <p className="assist-stats">
          <span><strong>{preview.feasible_count}</strong>/{preview.sampled} ứng viên đạt ({(preview.yield * 100).toFixed(1).replace(".", ",")}%)</span>
          <span className={preview.enough ? "is-ok" : "is-short"}>{preview.enough ? `Đủ lô ${preview.batch_size}` : `Không đủ lô ${preview.batch_size}`}</span>
        </p>
        {preview.target && preview.distribution.length > 0 && <div className="assist-bins" aria-label={`Phân bố ${DERIVED[preview.target]?.[0] ?? preview.target}`}>
          <small>Phân bố {DERIVED[preview.target]?.[0] ?? preview.target} · lô chọn đều mỗi nấc</small>
          {preview.distribution.map((b, i) => <div key={i} className="assist-bin">
            <span>{fmt(b.from)}–{fmt(b.to)}</span>
            <i style={{ width: `${(b.count / maxBin) * 100}%` }} />
            <em>{b.count}</em>
          </div>)}
        </div>}
        {Object.keys(preview.kept_ranges).length > 0 && <details className="assist-details"><summary>Khoảng giá trị của các bộ đạt</summary>
          <ul className="assist-list">{Object.entries(preview.kept_ranges).map(([k, [lo, hi]]) => {
            const p = params.find(x => x.key === k);
            return <li key={k}>{p?.label ?? k}: {fmt(lo)}–{fmt(hi)} {p?.unit}</li>;
          })}</ul>
        </details>}
        {Object.keys(preview.rejected_by_reason).length > 0 && <details className="assist-details"><summary>Lý do bị loại</summary>
          <ul className="assist-list">{Object.entries(preview.rejected_by_reason).sort((a, b) => b[1] - a[1]).map(([k, n]) => <li key={k}>{REJECT_LABELS[k] ?? k}: {n}</li>)}</ul>
        </details>}
      </div>}

      {proposal && usable && <div className="assist-actions">
        <label className="variant-value-field"><span>Số gợi ý</span>
          <input type="number" min={1} max={10} value={count} disabled={suggesting} onChange={e => setCount(Number(e.target.value))} /></label>
        <button className="primary" type="button" disabled={suggesting || isDirty} title={isDirty ? "Lưu khoảng trước khi xin gợi ý." : undefined}
          onClick={() => void onSuggest(Math.max(1, Math.min(10, Math.round(count) || 1)), proposal.constraints, proposal.relax ?? [])}>
          {suggesting && <span className="spinner" aria-hidden="true" />}
          Gợi ý theo đề xuất
        </button>
      </div>}
    </div>}

    {history.length > 1 && <details className="assist-details assist-history">
      <summary>Lịch sử ({history.length})</summary>
      <ul>{history.map(h => <li key={h.id}>
        <button type="button" className="link" onClick={() => setRecord(h)}>
          {h.prompt_text}</button> <small className="muted">{h.error_code ?? "đạt"}</small>
      </li>)}</ul>
    </details>}
  </section>;
}
