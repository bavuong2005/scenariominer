import { useEffect, useRef, useState, type ReactNode } from "react";
import SelectBox, { type SelectOption } from "./SelectBox";
import PlayerIcon from "./PlayerIcon";
import InfoTip from "./InfoTip";
import { TypeGlyph } from "./TypeGlyph";
import ParameterAssistPanel, { type AssistRecord } from "./ParameterAssistPanel";
import ParamSliders from "./ParamSliders";
import VariantStudio, { LevelPill, type JobState, type Level, type PickedResult, type SuggestResult } from "./VariantStudio";

/** Số thập phân kiểu Việt Nam (dấu phẩy) cho chữ hiển thị; tọa độ SVG vẫn dùng toFixed. */
const dec = (value: number, digits: number) => value.toFixed(digits).replace(".", ",");

type Role = "admin" | "engineer" | "reviewer";
type Run = {
  id: string;
  code: string;
  name: string;
  dataset: string;
  status: string;
  scene_count: number;
  event_count: number;
  is_mock: boolean;
};
type Parameter = {
  key: string;
  label: string;
  unit: string;
  observed: number;
  range_min: number | string;
  range_max: number | string;
  policy_min?: number;
  policy_max?: number;
  allowed_min?: number;
  allowed_max?: number;
  selected_value?: number;
};
type Scenario = {
  id: string;
  code: string;
  event_id: string;
  run_id: string;
  event_type: string;
  scene_id: string;
  start_time: number;
  end_time: number;
  confidence: number | null;
  status: string;
  parameters: Parameter[];
  xml_status: string;
  sim_status: string;
  sim_dirty: boolean;
  can_submit: boolean;
  can_download: boolean;
  is_mock?: boolean;
  ego_is_proxy?: boolean | null;
  ego_track_id?: string | null;
  parent_scenario_id?: string | null;
  variant_parameters?: Record<string, number> | null;
  failure_reason?: string | null;
  physics_status?: string | null;
  physics_checks?: PhysicsChecks | null;
  conflict_level?: Level | null;
  clip_start?: number | null;
};
type PhysicsViolation = {
  code: string;
  actor: string;
  value: number | null;
  limit: number | null;
  unit: string | null;
  t: number;
  count: number;
};
type PhysicsChecks = { version: string; status: string; violations: PhysicsViolation[] };
type Entry = {
  event: {
    id: string;
    code: string;
    event_type: string;
    scene_id: string;
    start_time: number;
    end_time: number;
    confidence: number | null;
  };
  scenario: Scenario | null;
};

const VARIANT_ADJUSTABLE_KEYS: Record<string, string[]> = {
  cut_in: ["start_time", "lane_change_duration", "initial_gap", "ego_speed", "actor_speed"],
  hard_braking: ["start_time", "speed_before", "speed_after", "brake_duration", "ego_speed", "initial_gap"],
  pedestrian_crossing: ["start_time", "ego_speed", "pedestrian_speed", "initial_distance", "crossing_duration"],
  oncoming_intrusion: ["initial_gap", "ego_speed", "actor_speed"],
  cut_out: ["start_time", "lane_change_duration", "initial_gap", "obstacle_gap", "ego_speed", "actor_speed"],
};

/** R59: lô biến thể và trợ lý tham số chỉ có mô hình nhanh cho ba loại này. */
const BATCH_TYPES = new Set(["cut_in", "hard_braking", "pedestrian_crossing"]);

const statusLabels: Record<string, string> = {
  queued: "Đang chờ",
  running: "Đang chạy",
  succeeded: "Hoàn tất",
  failed: "Thất bại",
  draft: "Bản nháp",
  submitted: "Chờ duyệt",
  approved: "Đã duyệt",
  rejected: "Từ chối",
  changes_requested: "Yêu cầu sửa",
  passed: "Chạy hết",
  unknown: "Chưa chạy",
  valid: "Hợp lệ",
  invalid: "Không hợp lệ",
};

/** R63: kết quả lần chạy gần nhất, tách XML / esmini; báo khi kết quả thuộc khoảng cũ. */
function LatestResult({ scenario }: { scenario: Scenario }) {
  const crash = scenario.conflict_level === "va_cham";
  return <div className={`latest-result${scenario.sim_dirty ? " is-stale" : ""}`} role="group" aria-label="Kết quả lần chạy gần nhất">
    <b className="latest-result-title">Kết quả lần chạy gần nhất</b>
    <span><small>XML</small><StateBadge value={scenario.xml_status} /></span>
    <span><small>esmini</small><StateBadge value={scenario.sim_status} />
      {crash && <span className="latest-result-warn" title="esmini chạy hết kịch bản nhưng có va chạm. Đây là cảnh báo, không chặn gửi duyệt.">Có va chạm</span>}</span>
    {scenario.sim_dirty && <span className="latest-result-stale">Kết quả của khoảng cũ. Chạy thử esmini lại trước khi gửi duyệt.</span>}
  </div>;
}

function StateBadge({ value, label }: { value: string; label?: string }) {
  return <span className={`badge ${value}`}>{label ?? statusLabels[value] ?? value}</span>;
}

const physicsLabels: Record<string, string> = {
  INIT_OVERLAP: "Chồng hình lúc khởi tạo",
  COLLISION: "Va chạm",
  SPEED_JUMP: "Tốc độ nhảy trong một tick",
  POSITION_JUMP: "Vị trí nhảy (dịch chuyển tức thời)",
  ACCEL_EXCEEDED: "Tăng tốc vượt ngưỡng",
  DECEL_EXCEEDED: "Giảm tốc vượt ngưỡng",
  FRICTION_EXCEEDED: "Vượt vòng tròn ma sát",
  JERK_EXCEEDED: "Jerk vượt ngưỡng",
  PED_SPEED_EXCEEDED: "Người đi bộ quá nhanh",
  PED_ACCEL_EXCEEDED: "Người đi bộ tăng/giảm tốc quá gắt",
};
const actorLabels: Record<string, string> = { Ego: "Ego", Actor: "Đối tượng", "Ego+Actor": "Ego và đối tượng" };

/** Cảnh báo kiểm tra vật lý quỹ đạo esmini (R14a). Không chặn gửi duyệt. */
function PhysicsPanel({ scenario }: { scenario: Scenario }) {
  const status = scenario.physics_status ?? "unknown";
  if (scenario.is_mock) return null;
  if (status === "unknown") return <p className="muted physics-note">Chưa có kết quả kiểm tra vật lý trên quỹ đạo esmini.</p>;
  const violations = scenario.physics_checks?.violations ?? [];
  if (status === "passed") return <p className="physics-panel is-passed" role="status">Kiểm tra vật lý: không thấy điểm bất hợp lý trên quỹ đạo esmini.</p>;
  return <details className="physics-panel is-warning">
    <summary>Kiểm chứng quỹ đạo tham chiếu · esmini: {violations.length} cảnh báo</summary>
    <ul>
      {violations.map(item => <li key={`${item.code}-${item.actor}`}>
        <b>{physicsLabels[item.code] ?? item.code}</b> · {actorLabels[item.actor] ?? item.actor} · lúc {dec(item.t, 2)} s
        {item.value != null && <> · {formatMeasure(item.value, item.unit ?? "")} {item.unit}{item.limit != null && <> (ngưỡng {formatMeasure(item.limit, item.unit ?? "")} {item.unit})</>}</>}
        {item.count > 1 && <> · {item.count} mẫu</>}
      </li>)}
    </ul>
  </details>;
}

function formatMeasure(value: number | string, unit: string) {
  // R63: độ chính xác của log không tới mm; 1 chữ số cho m, m/s và 2 chữ số cho s, gia tốc.
  const precision: Record<string, number> = { s: 2, m: 1, "m/s": 1, "m/s²": 2, "m/s^2": 2, "m/s³": 2 };
  const digits = precision[unit];
  const numeric = Number(value);
  if (digits === undefined || !Number.isFinite(numeric)) return String(value);
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: digits }).format(numeric);
}

// R26a: ego minh họa = không có xe nào trong log (ego_track_id null). `ego_is_proxy` chỉ nói ego không phải AV.
type EgoInfo = { ego_is_proxy?: boolean | null; ego_track_id?: string | null };
export function isSyntheticEgo(s?: EgoInfo | null): boolean {
  return !!s?.ego_is_proxy && !s?.ego_track_id;
}
export function egoLabel(s?: EgoInfo | null, missing = "Chưa có thông tin"): string {
  if (isSyntheticEgo(s)) return "Xe minh họa";
  if (!s?.ego_track_id) return missing;
  return s.ego_track_id === "AV" ? "AV (xe ghi log)" : `Xe ${s.ego_track_id} trong log`;
}

export function EventsWorkspace({
  runs,
  runId,
  onRunChange,
  run,
  entries,
  selectedId,
  selectedEntry,
  query,
  onQuery,
  eventTypeFilter,
  onEventTypeFilter,
  eventStatusFilter,
  onEventStatusFilter,
  onSelect,
  scenario,
  isDirty,
  role,
  loading,
  error,
  replay,
  download,
  onRangeChange,
  onSave,
  onCreateVariant,
  onSuggest,
  onCreatePicked,
  onJobStatus,
  onAskAssist,
  onAssistHistory,
  onValidate,
  onSubmit,
  onRetry,
  demo,
  typeLabels,
  mode = "originals", viewCounts, onViewChange,
  sourceCodes = {},
  onOpenSource,
  onOpenVariant,
}: {
  runs: Run[];
  runId: string;
  onRunChange: (id: string) => void;
  run: Run | null;
  entries: Entry[];
  selectedId: string;
  selectedEntry: Entry | null;
  query: string;
  onQuery: (value: string) => void;
  eventTypeFilter: string;
  onEventTypeFilter: (value: string) => void;
  eventStatusFilter: string;
  onEventStatusFilter: (value: string) => void;
  onSelect: (id: string) => void;
  scenario: Scenario | null;
  isDirty: boolean;
  role: Role;
  loading: boolean;
  error: string;
  replay: ReactNode;
  download: ReactNode;
  onRangeChange: (scenarioId: string, key: string, field: "range_min" | "range_max", value: string) => void;
  onSave: () => Promise<boolean>;
  onCreateVariant: (values: Record<string, number>) => Promise<Scenario>;
  onSuggest: (count: number, constraints?: unknown[], relax?: string[]) => Promise<SuggestResult>;
  onCreatePicked: (items: { values: Record<string, number> }[]) => Promise<PickedResult>;
  onJobStatus: (jobId: string) => Promise<JobState>;
  onAskAssist: (prompt: string) => Promise<AssistRecord>;
  onAssistHistory: () => Promise<AssistRecord[]>;
  onValidate: () => Promise<boolean>;
  onSubmit: () => Promise<boolean>;
  onRetry: () => void;
  demo: ReactNode;
  typeLabels: Record<string, string>;
  /** "variants": chế độ Biến thể của tab Kịch bản (R52), chỉ scenario có parent_scenario_id, gom theo nguồn. */
  mode?: "originals" | "variants";
  /** Số scenario của mỗi chế độ, cho nút chuyển Gốc / Biến thể đầu danh sách. */
  viewCounts?: { originals: number; variants: number };
  onViewChange?: (mode: "originals" | "variants") => void;
  sourceCodes?: Record<string, string>;
  onOpenSource?: (scenarioId: string) => void;
  onOpenVariant?: (scenarioId: string) => void;
}) {
  const isVariants = mode === "variants";
  const [sourceFilter, setSourceFilter] = useState("all");
  const canEdit = role === "engineer" || role === "admin";
  const rangeEditable = canEdit && (scenario?.status === "draft" || scenario?.status === "changes_requested");
  const [pendingAction, setPendingAction] = useState<"save" | "validate" | "submit" | null>(null);
  const [variantValues, setVariantValues] = useState<Record<string, string>>({});
  const [creatingVariant, setCreatingVariant] = useState(false);
  const [variantMessage, setVariantMessage] = useState("");
  const [variantError, setVariantError] = useState("");
  const variantScenarioId = useRef<string | null>(null);
  const adjustable = new Set(VARIANT_ADJUSTABLE_KEYS[scenario?.event_type ?? ""] ?? []);
  useEffect(() => {
    if (!scenario) { variantScenarioId.current = null; setVariantValues({}); return; }
    if (variantScenarioId.current === scenario.id) return;
    variantScenarioId.current = scenario.id;
    setVariantValues(Object.fromEntries(scenario.parameters.filter(item => VARIANT_ADJUSTABLE_KEYS[scenario.event_type]?.includes(item.key))
      .map(item => [item.key, String(item.selected_value ?? item.observed)])));
    setVariantMessage("");
    setVariantError("");
  }, [scenario]);
  const parameterErrors = (scenario?.parameters ?? []).map(parameter => {
    const minimumText = String(parameter.range_min ?? "").trim();
    const maximumText = String(parameter.range_max ?? "").trim();
    const minimum = Number(minimumText);
    const maximum = Number(maximumText);
    const allowedLo = parameter.allowed_min;
    const allowedHi = parameter.allowed_max;
    const message = !minimumText || !maximumText || !Number.isFinite(minimum) || !Number.isFinite(maximum)
      ? "Nhập số hữu hạn cho Min và Max."
      : minimum > maximum ? "Min phải nhỏ hơn hoặc bằng Max."
      : (allowedLo != null && minimum < allowedLo) || (allowedHi != null && maximum > allowedHi)
        ? `V1: Min/Max cần nằm trong khoảng bám log ${formatMeasure(allowedLo ?? 0, parameter.unit)}–${formatMeasure(allowedHi ?? maximum, parameter.unit)} ${parameter.unit}.`
        : "";
    return { key: parameter.key, message };
  });
  const hasInvalidRanges = parameterErrors.some(item => item.message);
  async function runAction(action: "save" | "validate" | "submit", callback: () => Promise<boolean>) {
    if (pendingAction) return;
    setPendingAction(action);
    try {
      await callback();
    } finally {
      setPendingAction(null);
    }
  }
  async function createVariant() {
    if (!scenario || creatingVariant || isDirty || pendingAction) return;
    const controls = scenario.parameters.filter(item => adjustable.has(item.key));
    const values = Object.fromEntries(controls.map(item => [item.key, Number(variantValues[item.key])])) as Record<string, number>;
    const invalid = controls.find(item => {
      const value = values[item.key];
      const lo = Number(item.policy_min ?? item.range_min);
      const hi = Number(item.policy_max ?? item.range_max);
      return !Number.isFinite(value) || value < lo || value > hi;
    });
    if (invalid) {
      const lo = Number(invalid.policy_min ?? invalid.range_min);
      const hi = Number(invalid.policy_max ?? invalid.range_max);
      setVariantError(`${invalid.label}: nhập giá trị trong khoảng hợp lệ ${formatMeasure(lo, invalid.unit)}–${formatMeasure(hi, invalid.unit)} ${invalid.unit}.`);
      setVariantMessage("");
      return;
    }
    setCreatingVariant(true);
    setVariantError("");
    setVariantMessage("Đang sinh .xosc mới và chạy kiểm chứng esmini…");
    try {
      const created = await onCreateVariant(values);
      setVariantMessage(`Đã tạo ${created.code} · XML ${statusLabels[created.xml_status] ?? created.xml_status} · esmini ${statusLabels[created.sim_status] ?? created.sim_status}.`);
    } catch (error) {
      setVariantMessage("");
      setVariantError(error instanceof Error ? error.message : String(error));
    } finally {
      setCreatingVariant(false);
    }
  }
  const filtered = entries.filter(entry => {
    const search = query.trim().toLowerCase();
    const matchesSearch = !search || entry.event.code.toLowerCase().includes(search) ||
      entry.scenario?.code.toLowerCase().includes(search) ||
      (typeLabels[entry.event.event_type] ?? entry.event.event_type).toLowerCase().includes(search);
    const matchesType = eventTypeFilter === "all" || entry.event.event_type === eventTypeFilter;
    const status = entry.scenario?.status ?? "unscenarized";
    const matchesStatus = eventStatusFilter === "all" || status === eventStatusFilter;
    const matchesSource = !isVariants || sourceFilter === "all" || entry.scenario?.parent_scenario_id === sourceFilter;
    return matchesSearch && matchesType && matchesStatus && matchesSource;
  });
  const sourceIds = [...new Set(entries.map(entry => entry.scenario?.parent_scenario_id).filter((id): id is string => !!id))];
  const queueGroups = isVariants
    ? sourceIds.map(id => ({ id, entries: filtered.filter(entry => entry.scenario?.parent_scenario_id === id) })).filter(group => group.entries.length)
    : [{ id: "all", entries: filtered }];
  const runOptions: SelectOption[] = runs.length
    ? runs.map(item => ({ value: item.id, label: item.code, description: `${item.dataset} · ${item.name}` }))
    : [{ value: "", label: "Chưa có lần chạy", description: "Chọn nguồn dữ liệu để bắt đầu" }];

  return <>
    <section className="run-context" aria-label="Lần chạy đang xem">
      <div className="run-context-main">
        <span className="run-context-label">Run đang xem</span>
        <strong>{run?.code ?? "Chưa có Run"}</strong>
        <span className="run-context-source">{run?.dataset ?? "—"} · {run?.name ?? "Chọn một lần chạy để xem dữ liệu"}</span>
      </div>
      <div className="run-context-counts" aria-label="Quy mô dữ liệu">
        <span><b>{run?.scene_count ?? 0}</b> scene</span>
        <span><b>{run?.event_count ?? entries.length}</b> sự kiện</span>
        {run && <><StateBadge value={run.status} /><StateBadge value={run.is_mock ? "mock" : "real"} label={run.is_mock ? "Dữ liệu mock" : "Pipeline thật"} /></>}
      </div>
      <label className="run-picker">Lần chạy
        <SelectBox ariaLabel="Chọn lần chạy" value={runId} options={runOptions}
          onChange={onRunChange} className="selectbox--run" placeholder="Chọn lần chạy" />
      </label>
    </section>

    <div className="workspace-shell events-workspace">
      <aside className="workspace-queue" aria-label={isVariants ? "Danh sách kịch bản đã sinh" : "Danh sách sự kiện"}>
        <div className="queue-heading">
          {viewCounts && onViewChange
            ? <div className="segmented queue-mode" role="group" aria-label="Loại kịch bản">
                <button type="button" className={!isVariants ? "is-active" : ""} aria-pressed={!isVariants} onClick={() => onViewChange("originals")}>Gốc <em>{viewCounts.originals}</em></button>
                <button type="button" className={isVariants ? "is-active" : ""} aria-pressed={isVariants} onClick={() => onViewChange("variants")}>Biến thể <em>{viewCounts.variants}</em></button>
              </div>
            : <h2>{isVariants ? "Biến thể" : "Kịch bản gốc"}</h2>}
          <span className="queue-count">{filtered.length}/{entries.length}</span>
        </div>
        <label className="sr-only" htmlFor="event-search">Tìm theo mã sự kiện, kịch bản hoặc loại</label>
        <input id="event-search" className="queue-search" type="search" placeholder={isVariants ? "Tìm mã kịch bản sinh" : "Tìm sự kiện hoặc kịch bản"} value={query} onChange={event => onQuery(event.target.value)} />
        <div className="event-filter-row">
          {isVariants && sourceIds.length > 0 && <label>Kịch bản gốc
            <SelectBox ariaLabel="Lọc theo kịch bản gốc" value={sourceFilter}
              options={[{ value: "all", label: "Tất cả kịch bản gốc" }, ...sourceIds.map(id => ({ value: id, label: sourceCodes[id] ?? id.slice(0, 8) }))]}
              className="selectbox--filter" onChange={setSourceFilter} />
          </label>}
          <label>Loại tình huống
            <SelectBox ariaLabel="Lọc theo loại tình huống" value={eventTypeFilter}
              options={[{ value: "all", label: "Tất cả" }, ...Object.entries(typeLabels).map(([value, label]) => ({ value, label }))]}
              className="selectbox--filter" onChange={onEventTypeFilter} />
          </label>
          <label>Trạng thái kịch bản
            <SelectBox ariaLabel="Lọc theo trạng thái kịch bản" value={eventStatusFilter}
              options={[{ value: "all", label: "Tất cả" }, ...(isVariants ? [] : [{ value: "unscenarized", label: "Chưa sinh kịch bản" }]), ...["draft", "submitted", "approved", "rejected", "changes_requested"].map(value => ({ value, label: statusLabels[value] }))]}
              className="selectbox--filter" onChange={onEventStatusFilter} />
          </label>
          {(eventTypeFilter !== "all" || eventStatusFilter !== "all" || query || sourceFilter !== "all") && <button type="button" className="link clear-filters" onClick={() => { onQuery(""); onEventTypeFilter("all"); onEventStatusFilter("all"); setSourceFilter("all"); }}>Xóa lọc</button>}
        </div>
        <div className="queue-list">
          {queueGroups.map(group => <div className={isVariants ? "queue-group" : undefined} key={group.id}>
            {isVariants && <div className="queue-group-head"><b>{sourceCodes[group.id] ?? "Kịch bản gốc"}</b><span>{typeLabels[group.entries[0].event.event_type] ?? group.entries[0].event.event_type} · {group.entries.length} kịch bản</span></div>}
            {group.entries.map(entry => {
              const key = entry.scenario?.id ?? entry.event.id;
              const isSelected = selectedId === key;
              return <button type="button" key={entry.event.id}
                className={`queue-item ${isSelected ? "is-selected" : ""}`} aria-pressed={isSelected}
                onClick={() => onSelect(key)}>
                <span className="queue-item-top"><b>{entry.scenario?.code ?? entry.event.code}</b><StateBadge value={entry.scenario?.status ?? "unknown"} label={entry.scenario ? statusLabels[entry.scenario.status] : "Chưa sinh kịch bản"} /></span>
                {isVariants
                  ? <span className="queue-item-type"><LevelPill level={entry.scenario?.conflict_level} /></span>
                  : <span className="queue-item-type"><TypeGlyph type={entry.event.event_type} />{typeLabels[entry.event.event_type] ?? entry.event.event_type}</span>}
                <span className="queue-item-meta">{isVariants
                  ? Object.entries(entry.scenario?.variant_parameters ?? {}).map(([k, v]) => { const p = entry.scenario?.parameters.find(item => item.key === k); return `${p?.label ?? k} ${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(v)} ${p?.unit ?? ""}`.trim(); }).join(" · ") || entry.event.code
                  : `${dec(entry.event.start_time, 1)}–${dec(entry.event.end_time, 1)} s · ${entry.event.code}`}</span>
              </button>;
            })}
          </div>)}
          {!filtered.length && (loading && !entries.length ? <WorkspaceSkeleton label="Đang tải sự kiện" /> : <div className="queue-empty-state"><p className="queue-empty">{error || (entries.length ? (isVariants ? "Không có kịch bản sinh khớp bộ lọc." : "Không có sự kiện khớp bộ lọc.") : isVariants ? "Run này chưa có biến thể. Chuyển sang Gốc, chọn một kịch bản và dùng khung Sinh kịch bản mới." : "Run này chưa có sự kiện.")}</p>{error && <button className="secondary" type="button" onClick={onRetry}>Thử tải lại</button>}</div>)}
        </div>
      </aside>

      <section className="workspace-stage event-stage" aria-label="Bằng chứng và thao tác sự kiện">
        {selectedEntry ? <>
          <header className="stage-heading">
            <div>
              <h2><TypeGlyph type={selectedEntry.event.event_type} />{typeLabels[selectedEntry.event.event_type] ?? selectedEntry.event.event_type}</h2>
              <p className="stage-meta"><b>{scenario?.code ?? selectedEntry.event.code}</b><span>Sự kiện {selectedEntry.event.code}</span><span>Scene {selectedEntry.event.scene_id.slice(0, 8)}</span></p>
            </div>
            <StateBadge value={scenario?.status ?? "unknown"} label={scenario ? statusLabels[scenario.status] : "Chưa sinh kịch bản"} />
          </header>
          {error && <div className="workspace-inline-error" role="alert"><span>{error}</span><button type="button" className="secondary" onClick={onRetry}>Thử tải lại</button></div>}

          <div className="event-evidence">
            {isVariants && scenario && <p className="variant-road-note" role="note">Biến thể chạy trên đường thẳng minh họa, chưa trên bản đồ AV2 của log; không có panel log gốc vì quỹ đạo biến thể là quỹ đạo suy ra.</p>}
            {scenario ? replay : <div className="workspace-empty" role="status">
              <b>Sự kiện chưa có kịch bản để phát lại</b>
              <span>Run vẫn lưu event {selectedEntry.event.code} tại {dec(selectedEntry.event.start_time, 2)}–{dec(selectedEntry.event.end_time, 2)} s.</span>
            </div>}
          </div>

          <div className="event-data-strip">
            <span><small>Sự kiện trong log</small><b className="num">{dec(selectedEntry.event.start_time, 1)}–{dec(selectedEntry.event.end_time, 1)} s</b></span>
            {scenario?.clip_start != null && !scenario.parent_scenario_id && <span title="Kịch bản cắt từ log: thêm 2 s trước sự kiện. t = 0 của kịch bản ứng với mốc này trong log."><small>Kịch bản bắt đầu</small><b className="num">{dec(scenario.clip_start, 1)} s trong log</b></span>}
            <span><small>Độ tin cậy</small>{selectedEntry.event.confidence == null ? <b className="is-missing" title="Detector luật trả có hoặc không, không có điểm tin cậy. Dùng mức xung đột để ưu tiên.">Không áp dụng (detector luật)</b> : <b className="num">{dec(selectedEntry.event.confidence, 2)}</b>}</span>
            <span><small>Ego</small><b>{egoLabel(scenario)}</b></span>
            {scenario?.conflict_level && <span><small>Mức xung đột (esmini)</small><b><LevelPill level={scenario.conflict_level} /></b></span>}
          </div>
          {scenario && <LatestResult scenario={scenario} />}

          {scenario && <>
            {scenario.failure_reason && <p className="error" role="alert">{scenario.failure_reason}</p>}
            <PhysicsPanel scenario={scenario} />
            <div className="event-operations">
              <div className="section-heading"><h3>Tham số kịch bản</h3></div>
              <div className="parameter-edit-state" role="status">
                {(isDirty || pendingAction === "save") && <span className="is-dirty">{pendingAction === "save" ? "Đang lưu khoảng…" : "Chưa lưu thay đổi"}</span>}
              </div>
              {download && <div className="event-zip">{download}</div>}
              {scenario.parent_scenario_id && <div className="variant-origin">
                <span>Sinh từ <b>{sourceCodes[scenario.parent_scenario_id] ?? scenario.code.replace(/-V\d+$/, "")}</b></span>
                {onOpenSource && <button type="button" className="secondary" onClick={() => onOpenSource(scenario.parent_scenario_id!)}>Mở kịch bản gốc</button>}
              </div>}
              <ParamSliders scenarioId={scenario.id} parameters={scenario.parameters}
                errors={Object.fromEntries(parameterErrors.filter(item => item.message).map(item => [item.key, item.message]))}
                canEditRange={rangeEditable && !pendingAction} adjustable={isVariants ? new Set() : adjustable}
                fixedValues={isVariants ? scenario.variant_parameters ?? {} : undefined}
                variantValues={Object.fromEntries(scenario.parameters.map(item => [item.key, variantValues[item.key] ?? String(item.selected_value ?? item.observed)]))}
                canEditValue={canEdit && !creatingVariant && !isDirty}
                onRange={(key, field, value) => onRangeChange(scenario.id, key, field, value)}
                onValue={(key, value) => { setVariantValues(current => ({ ...current, [key]: value })); setVariantError(""); }} />
              {!isVariants && <><div className="single-variant">
                <div><b>Một kịch bản theo Giá trị tạo</b></div>
                <button className="secondary" type="button" disabled={!canEdit || scenario.status !== "draft" || scenario.is_mock || isDirty || creatingVariant || !!pendingAction || !scenario.parameters.some(parameter => adjustable.has(parameter.key))} onClick={() => void createVariant()}>
                  {creatingVariant && <span className="spinner" aria-hidden="true" />}
                  {creatingVariant ? "Đang sinh và kiểm chứng…" : "Tạo 1 kịch bản"}
                </button>
              </div>
              {variantMessage && <p className="variant-status" role="status">{variantMessage}</p>}
              {variantError && <p className="error" role="alert">{variantError}</p>}
              {!BATCH_TYPES.has(scenario.event_type) ? <p className="variant-status" role="note">
                Lô biến thể và trợ lý tham số chưa hỗ trợ loại này. Dùng “Tạo 1 kịch bản” để sinh từng biến thể (đường thẳng minh họa).
              </p> : <VariantStudio scenarioId={scenario.id} params={scenario.parameters}
                usable={canEdit && scenario.status === "draft" && !scenario.is_mock}
                blockedReason={scenario.is_mock ? "Run demo không có dữ liệu logic để sinh kịch bản mới. Hãy dùng Run pipeline thật."
                  : !canEdit ? "Chỉ kỹ sư kịch bản và admin sinh được kịch bản mới."
                  : "Chỉ sinh kịch bản mới từ kịch bản Bản nháp."}
                isDirty={isDirty} egoSynthetic={isSyntheticEgo(scenario)}
                onSuggest={onSuggest} onCreatePicked={onCreatePicked} onJobStatus={onJobStatus} onOpenScenario={onOpenVariant ?? onSelect}
                renderAdvanced={(suggest, busy) => <ParameterAssistPanel scenario={scenario} params={scenario.parameters} canEdit={canEdit} isDirty={isDirty}
                  onAsk={onAskAssist} onHistory={onAssistHistory} onSuggest={suggest} suggesting={busy}
                  onFillRanges={changes => changes.forEach(change => {
                    onRangeChange(scenario.id, change.key, "range_min", String(change.min));
                    onRangeChange(scenario.id, change.key, "range_max", String(change.max));
                  })} />} />}</>}
              <div className="actions event-actions">
                <button className="secondary" disabled={!canEdit || !isDirty || hasInvalidRanges || !!pendingAction} onClick={() => void runAction("save", onSave)}>{pendingAction === "save" ? "Đang lưu…" : "Lưu khoảng"}</button>
                <button className="secondary" disabled={!canEdit || isDirty || !!pendingAction} title={isDirty ? "Lưu khoảng trước khi kiểm chứng." : undefined} onClick={() => void runAction("validate", onValidate)}>{pendingAction === "validate" ? "Đang kiểm chứng…" : "Kiểm chứng bằng esmini"}</button>
                <button className="primary" disabled={!canEdit || !scenario.can_submit || isDirty || !!pendingAction} title={isDirty ? "Lưu khoảng trước khi gửi duyệt." : undefined} onClick={() => void runAction("submit", onSubmit)}>{pendingAction === "submit" ? "Đang gửi…" : "Gửi duyệt"}</button>
                {scenario.is_mock && <span className="mock-note">Run mock, không phải kết quả pipeline thật.</span>}
              </div>
            </div>
          </>}
        </> : loading ? <WorkspaceSkeleton label="Đang tải bằng chứng sự kiện" /> : error ? <WorkspaceEmpty title="Không tải được dữ liệu" detail={error} onRetry={onRetry} /> : <div className="workspace-empty"><b>Chọn một sự kiện</b><span>Chọn một dòng ở danh sách để xem quỹ đạo và dữ liệu trích xuất.</span></div>}
      </section>
    </div>

    {!isVariants && <details className="sample-disclosure">
      <summary>Ca mẫu CARLA <span>Video quay sẵn · không thuộc kết quả Run đang chọn</span></summary>
      <div className="sample-content">{demo}</div>
    </details>}
  </>;
}

export function ReviewWorkspace({
  scenarios,
  selectedId,
  query,
  onQuery,
  onSelect,
  scenario,
  role,
  loading,
  error,
  simulator,
  download,
  comment,
  onComment,
  onDecision,
  onRetry,
  typeLabels,
}: {
  scenarios: Scenario[];
  selectedId: string;
  query: string;
  onQuery: (value: string) => void;
  onSelect: (id: string) => void;
  scenario: Scenario | null;
  role: Role;
  loading: boolean;
  error: string;
  simulator: ReactNode;
  download: ReactNode;
  comment: string;
  onComment: (value: string) => void;
  onDecision: (decision: "approve" | "request_changes" | "reject") => Promise<boolean>;
  onRetry: () => void;
  typeLabels: Record<string, string>;
}) {
  const [focusMode, setFocusMode] = useState(false);
  const [decisionPending, setDecisionPending] = useState(false);
  async function submitDecision(decision: "approve" | "request_changes" | "reject") {
    if (decisionPending) return;
    setDecisionPending(true);
    try { await onDecision(decision); }
    finally { setDecisionPending(false); }
  }
  const filtered = scenarios.filter(item => !query.trim() || item.code.toLowerCase().includes(query.trim().toLowerCase()) || (typeLabels[item.event_type] ?? item.event_type).toLowerCase().includes(query.trim().toLowerCase()));

  return <div className={`workspace-shell review-workspace ${focusMode ? "is-focus-mode" : ""}`}>
    <aside className="workspace-queue review-queue" aria-label="Kịch bản chờ duyệt">
      <div className="queue-heading"><h2>Chờ duyệt</h2><span className="queue-count">{filtered.length}/{scenarios.length}</span></div>
      <label className="sr-only" htmlFor="review-search">Tìm kịch bản theo mã hoặc loại</label>
      <input id="review-search" className="queue-search" type="search" placeholder="Tìm kịch bản" value={query} onChange={event => onQuery(event.target.value)} />
      <div className="queue-list">
        {filtered.map(item => {
          const isSelected = selectedId === item.id;
          return <button type="button" key={item.id} className={`queue-item ${isSelected ? "is-selected" : ""}`} aria-pressed={isSelected} onClick={() => onSelect(item.id)}>
            <span className="queue-item-top"><b><TypeGlyph type={item.event_type} />{typeLabels[item.event_type] ?? item.event_type}</b><StateBadge value={item.status} label={statusLabels[item.status] ?? item.status} /></span>
            <span className="queue-item-type review-scenario-code">{item.code}</span>
            <span className="queue-item-meta">{dec(item.start_time, 1)}–{dec(item.end_time, 1)} s · {item.scene_id.slice(0, 8)}</span>
          </button>;
        })}
        {!filtered.length && (loading && !scenarios.length ? <WorkspaceSkeleton label="Đang tải hàng duyệt" /> : <div className="queue-empty-state"><p className="queue-empty">{error || (scenarios.length ? "Không có kịch bản khớp bộ lọc." : "Hàng duyệt đang trống.")}</p>{error && <button className="secondary" type="button" onClick={onRetry}>Thử tải lại</button>}</div>)}
      </div>
    </aside>

    <section className="workspace-stage review-stage" aria-label="Bằng chứng mô phỏng">
      {scenario ? <>
        <header className="stage-heading review-stage-heading">
          <div className="review-identity"><h2><TypeGlyph type={scenario.event_type} />{typeLabels[scenario.event_type] ?? scenario.event_type}</h2><p><span className="review-scenario-code">{scenario.code}</span> · Scene {scenario.scene_id.slice(0, 8)} · {dec(scenario.start_time, 1)}–{dec(scenario.end_time, 1)} s trong log</p></div>
          <div className="review-heading-actions">
            <StateBadge value={scenario.status} label={statusLabels[scenario.status] ?? scenario.status} />
            <button type="button" className="secondary focus-mode-toggle" aria-pressed={focusMode}
              title={focusMode ? "Khôi phục bố cục duyệt" : "Mở rộng vùng mô phỏng"}
              aria-label={focusMode ? "Khôi phục bố cục duyệt" : "Mở rộng vùng mô phỏng"}
              onClick={() => setFocusMode(value => !value)}><PlayerIcon kind={focusMode ? "collapse" : "expand"} /></button>
          </div>
        </header>
        {error && <div className="workspace-inline-error" role="alert"><span>{error}</span><button type="button" className="secondary" onClick={onRetry}>Thử tải lại</button></div>}
        <div className="review-evidence">{simulator}</div>
        <details className="review-validation-details">
          <summary>Thông tin kiểm chứng</summary>
          <div className="event-data-strip review-data-strip">
            <span><small>Tệp kịch bản XML</small><b>{statusLabels[scenario.xml_status] ?? scenario.xml_status}</b></span>
            <span><small>Chạy thử pipeline (esmini)</small><b>{statusLabels[scenario.sim_status] ?? scenario.sim_status}{scenario.conflict_level === "va_cham" && " · có va chạm"}</b></span>
            <span><small>Xe được chọn làm ego</small><b>{egoLabel(scenario, "Chưa rõ")}</b></span>
            <span><small>Độ dài sự kiện trong log</small><b>{scenario.end_time - scenario.start_time > 0 ? `${dec((scenario.end_time - scenario.start_time), 1)} s` : "—"}</b></span>
          </div>
        </details>
        <PhysicsPanel scenario={scenario} />
      </> : loading ? <WorkspaceSkeleton label="Đang tải hàng duyệt" /> : error ? <WorkspaceEmpty title="Không tải được hàng duyệt" detail={error} onRetry={onRetry} /> : <div className="workspace-empty"><b>Chọn một kịch bản đang chờ</b><span>Bằng chứng, tham số và quyết định của kịch bản sẽ hiện tại đây.</span></div>}
    </section>

    <aside className="workspace-decision" aria-label="Thông tin và quyết định duyệt">
      {scenario ? <>
        <div className="decision-heading"><h2>Quyết định</h2><span>{scenario.parameters.length} tham số</span></div>
        <div className="review-parameter-list">
          {scenario.parameters.map(parameter => <div className="review-parameter" key={parameter.key}>
            <span>{parameter.label}</span><b>{formatMeasure(parameter.observed, parameter.unit)} {parameter.unit}</b><small>Khoảng {formatMeasure(parameter.range_min, parameter.unit)}–{formatMeasure(parameter.range_max, parameter.unit)} {parameter.unit}</small>
          </div>)}
        </div>
        {scenario.is_mock && <p className="mock-note">Kịch bản demo; không phải dữ liệu pipeline thật.</p>}
        {isSyntheticEgo(scenario) && <p className="proxy-note">Ego là xe minh họa, không phải xe AV có trong log.</p>}
        <div className="review-comment-heading">
          <label className="review-comment" htmlFor="review-comment">Ghi chú duyệt</label>
          <InfoTip attention label="Điều kiện ghi chú và quyền duyệt" text={"Ghi chú bắt buộc khi yêu cầu sửa hoặc từ chối; chấp nhận không bắt buộc. " + (role !== "reviewer" ? "Chuyển sang tài khoản Người duyệt để ghi quyết định." : scenario.status !== "submitted" ? "Chỉ kịch bản đang chờ duyệt mới nhận quyết định." : "Nhập lý do hoặc hướng cần chỉnh sửa trước khi gửi.")} />
        </div>
        <textarea id="review-comment" aria-describedby="review-comment-help" value={comment} disabled={role !== "reviewer" || decisionPending} onChange={event => onComment(event.target.value)} placeholder={role !== "reviewer" ? "Chỉ Người duyệt được ghi quyết định" : "Ghi lý do hoặc hướng chỉnh sửa…"} />
        <span className="sr-only" id="review-comment-help">Ghi chú bắt buộc khi yêu cầu sửa hoặc từ chối, không bắt buộc khi chấp nhận.</span>
        {role !== "reviewer" && <p className="sr-only" id="decision-guidance">Chuyển sang tài khoản người duyệt để ghi quyết định.</p>}
        {role === "reviewer" && scenario.status !== "submitted" && <p className="sr-only" id="decision-guidance">Chỉ kịch bản đang chờ duyệt mới nhận quyết định.</p>}
        {role === "reviewer" && scenario.status === "submitted" && !comment.trim() && <p className="sr-only" id="decision-guidance">Yêu cầu sửa và từ chối cần có ghi chú.</p>}
        <div className="decision-actions">
          <button className="primary" aria-describedby={role !== "reviewer" || scenario.status !== "submitted" || !comment.trim() ? "decision-guidance" : undefined} disabled={role !== "reviewer" || scenario.status !== "submitted" || decisionPending} onClick={() => void submitDecision("approve")}>{decisionPending ? "Đang ghi quyết định…" : "Chấp nhận"}</button>
          <button className="secondary" aria-describedby={role !== "reviewer" || scenario.status !== "submitted" || !comment.trim() ? "decision-guidance" : undefined} disabled={role !== "reviewer" || scenario.status !== "submitted" || !comment.trim() || decisionPending} onClick={() => void submitDecision("request_changes")}>Yêu cầu sửa</button>
          <button className="danger" aria-describedby={role !== "reviewer" || scenario.status !== "submitted" || !comment.trim() ? "decision-guidance" : undefined} disabled={role !== "reviewer" || scenario.status !== "submitted" || !comment.trim() || decisionPending} onClick={() => void submitDecision("reject")}>Từ chối</button>
        </div>
        {download && <div className="decision-artifact-footer">{download}</div>}
      </> : <div className="workspace-empty"><b>Chưa có lựa chọn</b><span>Thông tin và quyết định duyệt sẽ theo kịch bản đang chọn.</span></div>}
    </aside>
  </div>;
}

function WorkspaceSkeleton({ label }: { label: string }) {
  return <div className="workspace-skeleton" aria-label={label} aria-busy="true" role="status">
    <span /><span /><span /><i /><small>{label}…</small>
  </div>;
}

function WorkspaceEmpty({ title, detail, onRetry }: { title: string; detail: string; onRetry: () => void }) {
  return <div className="workspace-empty" role="alert">
    <b>{title}</b><span>{detail}</span>
    <button className="secondary" type="button" onClick={onRetry}>Thử tải lại</button>
  </div>;
}
