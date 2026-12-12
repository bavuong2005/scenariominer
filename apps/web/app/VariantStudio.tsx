"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { fmtValue } from "./ParamSliders";

/** Sinh kịch bản mới (R52): gợi ý → tick → sinh. Cơ bản theo mức nguy hiểm (R51), Nâng cao qua trợ lý (R47). */

export type Level = "va_cham" | "nghiem_trong" | "nhe" | "khong";
export type Suggestion = {
  values: Record<string, number>;
  predicted_level: Level | null;
  predicted_min_ttc: number | null;
  widened: boolean;
  target_value?: number | null;
};
export type SuggestResult = { mode: "criticality" | "constrained"; requested: number; message: string; suggestions: Suggestion[]; selection?: { target?: string | null; enough?: boolean } };

/** Khớp `PICKED_MAX` ở backend: số bộ tối đa một lần POST /variants/batch. */
const PICKED_MAX = 50;
/** Khóa một gợi ý theo giá trị tham số, để gộp các lần gợi ý và giữ dấu chọn. */
const keyOf = (s: { values: Record<string, number> }) => JSON.stringify(Object.entries(s.values).sort(([a], [b]) => a.localeCompare(b)));
export type PickedResult = {
  requested: number;
  accepted_count: number;
  message?: string;
  jobs: { id: string; status: string; values: Record<string, number>; predicted_level?: Level | null }[];
  rejected: { values: Record<string, number>; reason: string }[];
};
export type JobState = { status: string; error?: string | null; scenario?: { id: string; code: string; sim_status: string; conflict_level?: Level | null } | null };
type Param = { key: string; label: string; unit: string };

export const LEVELS: { key: Level; label: string }[] = [
  { key: "va_cham", label: "Va chạm" },
  { key: "nghiem_trong", label: "Rất nguy hiểm" },
  { key: "nhe", label: "Nguy hiểm" },
  { key: "khong", label: "An toàn" },
];
const levelLabel = (level: Level | null | undefined) => LEVELS.find(l => l.key === level)?.label ?? "Chưa rõ";
const REJECT_LABELS: Record<string, string> = {
  OUT_OF_RANGE: "ngoài khoảng cho phép",
  CONCRETE_INVALID: "vi phạm ràng buộc vật lý (V2)",
  PROFILE_ACCEL_EXCEEDED: "gia tốc vượt giới hạn",
  PED_SPEED_EXCEEDED: "người đi bộ quá 3 m/s",
};
const JOB_LABELS: Record<string, string> = { queued: "Đang chờ", running: "Đang sinh", succeeded: "Đã tạo", failed: "Lỗi" };

export function LevelPill({ level }: { level: Level | null | undefined }) {
  return <span className={`level-pill level-${level ?? "none"}`}><i aria-hidden="true" />{levelLabel(level)}</span>;
}

export default function VariantStudio({
  scenarioId,
  params,
  usable,
  blockedReason,
  isDirty,
  egoSynthetic,
  onSuggest,
  onCreatePicked,
  onJobStatus,
  onOpenScenario,
  renderAdvanced,
}: {
  scenarioId: string;
  params: Param[];
  usable: boolean;
  blockedReason: string;
  isDirty: boolean;
  egoSynthetic: boolean;
  onSuggest: (count: number, constraints?: unknown[], relax?: string[]) => Promise<SuggestResult>;
  onCreatePicked: (items: { values: Record<string, number> }[]) => Promise<PickedResult>;
  onJobStatus: (jobId: string) => Promise<JobState>;
  onOpenScenario: (scenarioId: string) => void;
  renderAdvanced: (suggest: (count: number, constraints: unknown[], relax: string[]) => Promise<void>, busy: boolean) => ReactNode;
}) {
  const [mode, setMode] = useState<"basic" | "advanced">("basic");
  const [count, setCount] = useState(10);
  const [busy, setBusy] = useState<"suggest" | "create" | null>(null);
  const [result, setResult] = useState<SuggestResult | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [added, setAdded] = useState(0);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<PickedResult | null>(null);
  const [jobs, setJobs] = useState<Record<string, JobState>>({});
  const polling = useRef(0);

  useEffect(() => {
    setResult(null); setPicked(new Set()); setAdded(0); setError(""); setCreated(null); setJobs({});
    polling.current++;
  }, [scenarioId]);
  useEffect(() => () => { polling.current++; }, []);

  async function suggest(n: number, constraints?: unknown[], relax?: string[]) {
    if (busy) return;
    setBusy("suggest"); setError(""); setCreated(null); setJobs({});
    try {
      const res = await onSuggest(n, constraints, relax);
      const rank = (level: Level | null) => { const i = LEVELS.findIndex(l => l.key === level); return i < 0 ? LEVELS.length : i; };
      // Gộp vào danh sách đang có (Cơ bản rồi Nâng cao) thay vì thay thế; bộ trùng giá trị chỉ giữ một.
      const previous = result?.suggestions ?? [];
      const seen = new Set(previous.map(keyOf));
      const fresh = res.suggestions.filter(s => { const k = keyOf(s); if (seen.has(k)) return false; seen.add(k); return true; });
      const merged = [...previous, ...fresh].sort((a, b) => rank(a.predicted_level) - rank(b.predicted_level)
        || (a.predicted_min_ttc ?? Infinity) - (b.predicted_min_ttc ?? Infinity));
      setResult({ ...res, suggestions: merged });
      setAdded(fresh.length);
      setPicked(current => new Set([...current, ...fresh.map(keyOf)]));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function create() {
    if (!result || busy || !picked.size || picked.size > PICKED_MAX) return;
    setBusy("create"); setError("");
    try {
      const res = await onCreatePicked(result.suggestions.filter(s => picked.has(keyOf(s))).map(s => ({ values: s.values })));
      setCreated(res);
      setResult(null);
      setPicked(new Set());
      void poll(res.jobs.map(j => j.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function poll(ids: string[]) {
    const token = ++polling.current;
    let pending = ids;
    for (let i = 0; i < 300 && pending.length && token === polling.current; i++) {
      await new Promise(resolve => setTimeout(resolve, 2000));
      if (token !== polling.current) return;
      const states = await Promise.all(pending.map(id => onJobStatus(id).then(s => [id, s] as const).catch(() => [id, null] as const)));
      if (token !== polling.current) return;
      setJobs(current => ({ ...current, ...Object.fromEntries(states.filter(([, s]) => s).map(([id, s]) => [id, s as JobState])) }));
      pending = states.filter(([, s]) => !s || s.status === "queued" || s.status === "running").map(([id]) => id);
    }
  }

  const suggestions = result?.suggestions ?? [];
  const allPicked = suggestions.length > 0 && picked.size === suggestions.length;
  const counts = LEVELS.map(l => ({ ...l, n: suggestions.filter(s => s.predicted_level === l.key).length }));
  const toggle = (i: string) => setPicked(current => { const next = new Set(current); if (next.has(i)) next.delete(i); else next.add(i); return next; });
  const paramOf = (key: string) => params.find(p => p.key === key);
  const doneCount = created ? created.jobs.filter(j => jobs[j.id]?.status === "succeeded").length : 0;

  return <section className="studio" aria-label="Sinh kịch bản mới">
    <header className="studio-head">
      <div>
        <h3>Sinh kịch bản mới</h3>
      </div>
      <div className="segmented" role="tablist" aria-label="Chế độ gợi ý">
        <button type="button" role="tab" aria-selected={mode === "basic"} className={mode === "basic" ? "is-active" : ""} onClick={() => setMode("basic")}>Cơ bản</button>
        <button type="button" role="tab" aria-selected={mode === "advanced"} className={mode === "advanced" ? "is-active" : ""} onClick={() => setMode("advanced")}>Nâng cao <span className="assist-badge">AI</span></button>
      </div>
    </header>

    {!usable ? <p className="studio-blocked">{blockedReason}</p> : <>
      {mode === "basic" ? <div className="studio-basic">
        <div className="studio-controls">
          <label className="count-field"><span>Số gợi ý</span>
            <input type="range" min={1} max={50} value={count} disabled={!!busy} onChange={e => setCount(Number(e.target.value))} aria-label="Số kịch bản gợi ý" />
            <input type="number" min={1} max={50} value={count} disabled={!!busy} onChange={e => setCount(Math.max(1, Math.min(50, Number(e.target.value) || 1)))} aria-label="Số kịch bản gợi ý (nhập số)" />
          </label>
          <button className="primary" type="button" disabled={!!busy || isDirty} title={isDirty ? "Lưu khoảng trước khi xin gợi ý." : undefined} onClick={() => void suggest(count)}>
            {busy === "suggest" && <span className="spinner" aria-hidden="true" />}
            {busy === "suggest" ? "Đang tính gợi ý…" : result ? "Gợi ý thêm" : "Gợi ý kịch bản"}
          </button>
        </div>
      </div> : <div className="studio-advanced">{renderAdvanced((n, c, r) => suggest(Math.max(1, Math.min(10, n)), c, r), busy === "suggest")}</div>}

      {isDirty && <p className="studio-note">Lưu khoảng Min/Max trước khi xin gợi ý.</p>}
      {error && <p className="error" role="alert">{error}</p>}

      {result && <div className="suggestions" aria-live="polite">
        <div className="suggestions-bar">
          <label className="check-all"><input type="checkbox" checked={allPicked} ref={el => { if (el) el.indeterminate = picked.size > 0 && !allPicked; }} disabled={!suggestions.length} onChange={() => setPicked(allPicked ? new Set() : new Set(suggestions.map(keyOf)))} />
            {suggestions.length ? `Đã chọn ${picked.size}/${suggestions.length}` : "Không có gợi ý"}</label>
          <div className="level-tally" aria-label="Phân bố mức nguy hiểm dự đoán">
            {counts.filter(c => c.n).map(c => <span key={c.key} className={`tally level-${c.key}`}><i aria-hidden="true" />{c.label} {c.n}</span>)}
          </div>
        </div>
        {added < result.requested && <p className="studio-note">{added ? `Lần này thêm ${added}/${result.requested} bộ mới.` : "Lần này không có bộ mới."} {result.message || "Không đủ tổ hợp hợp lệ trong khoảng hiện tại; thử nới Min/Max."}</p>}
        {picked.size > PICKED_MAX && <p className="studio-note">Mỗi lần sinh tối đa {PICKED_MAX} kịch bản; bỏ chọn bớt {picked.size - PICKED_MAX} bộ.</p>}
        <ul className="suggestion-list">
          {suggestions.map(s => { const k = keyOf(s); return <li key={k}>
            <label className={`suggestion level-${s.predicted_level ?? "none"} ${picked.has(k) ? "is-picked" : ""}`}>
              <input type="checkbox" checked={picked.has(k)} onChange={() => toggle(k)} />
              <span className="suggestion-level"><LevelPill level={s.predicted_level} />
                <small>TTC {s.predicted_min_ttc == null ? "không tiếp cận" : `${fmtValue(s.predicted_min_ttc, "s")} s`}</small></span>
              <span className="suggestion-values">{Object.entries(s.values).map(([k, v]) => { const p = paramOf(k); return <span key={k}><small>{p?.label ?? k}</small><span><b>{fmtValue(v, p?.unit ?? "")}</b> {p?.unit}</span></span>; })}</span>
              {s.widened && <span className="widened-tag" title="Bộ này lấy từ khoảng bám log rộng hơn Min/Max đã lưu">ngoài Min/Max</span>}
            </label>
          </li>; })}
        </ul>
        <div className="suggestions-actions">
          <small className="muted">Mức là ước tính khi ego không phản ứng{egoSynthetic ? ", trên xe minh họa" : ""}. Mức thật đo lại bằng esmini sau khi sinh.</small>
          <button className="secondary" type="button" disabled={!!busy} onClick={() => { setResult(null); setPicked(new Set()); setAdded(0); }}>Bỏ gợi ý</button>
          <button className="primary" type="button" disabled={!!busy || !picked.size || picked.size > PICKED_MAX || isDirty} onClick={() => void create()}>
            {busy === "create" && <span className="spinner" aria-hidden="true" />}
            {busy === "create" ? "Đang xếp hàng…" : `Sinh ${picked.size} kịch bản`}
          </button>
        </div>
      </div>}

      {created && <div className="created" role="status">
        <div className="created-head"><b>{created.message ?? `Tạo được ${created.accepted_count}/${created.requested} biến thể.`}</b><span>{doneCount}/{created.jobs.length} đã chạy xong esmini</span></div>
        <ul className="created-list">
          {created.jobs.map(job => {
            const state = jobs[job.id];
            const status = state?.status ?? job.status;
            return <li key={job.id} className={`created-row is-${status}`}>
              <LevelPill level={state?.scenario?.conflict_level ?? job.predicted_level} />
              <span className="created-code">{state?.scenario?.code ?? "Đang chờ worker"}</span>
              <span className="created-status">{(status === "queued" || status === "running") && <span className="spinner" aria-hidden="true" />}{JOB_LABELS[status] ?? status}{state?.scenario && <> · esmini {state.scenario.sim_status === "passed" ? "đạt" : state.scenario.sim_status}</>}{state?.error && <> · {state.error}</>}</span>
              {state?.scenario && <button type="button" className="link" onClick={() => onOpenScenario(state.scenario!.id)}>Mở</button>}
            </li>;
          })}
        </ul>
        {!!created.rejected.length && <details className="created-rejected"><summary>{created.rejected.length} kịch bản bị loại khi kiểm lại</summary>
          <ul>{created.rejected.map((r, i) => <li key={i}>{REJECT_LABELS[r.reason] ?? r.reason}</li>)}</ul></details>}
      </div>}
    </>}
  </section>;
}
