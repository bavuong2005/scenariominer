"use client";

/** Số thập phân kiểu Việt Nam (dấu phẩy) cho chữ hiển thị; tọa độ SVG vẫn dùng toFixed. */
const dec = (value: number, digits: number) => value.toFixed(digits).replace(".", ",");

import { useCallback, useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import SimReplay from "./SimReplay";
import PlayerIcon from "./PlayerIcon";
import MediaTimeline from "./MediaTimeline";
import SelectBox, { type SelectOption } from "./SelectBox";

type Simulator = "esmini" | "carla_opendrive";
type View = Simulator | "2d";
type CameraView = "chase" | "driver" | "top";
type CameraChoice = { id: CameraView; label: string; description: string };
type Job = {
  id: string;
  simulator: Simulator;
  status: "queued" | "running" | "succeeded" | "failed";
  error: string | null;
  priority?: number;
  available_views?: CameraView[];
  map_name?: string | null;
  physics_result?: { status: string; reason?: string | null; version?: string;
    tracking_status?: string; physics_status?: string;
    speed_series?: Record<string, number[][]>;
    comparison?: Record<string, { speed_rms: number; speed_max_abs: number }>;
    violations?: { code: string; actor: string; t: number; end_time?: number; value?: number | null; limit?: number | null; unit?: string | null }[] } | null;
};

const names: Record<Simulator, string> = {
  esmini: "esmini",
  carla_opendrive: "CARLA (OpenDRIVE)",
};
const physicsStatuses: Record<string, string> = {passed:"Không phát hiện vi phạm",warning:"Có cảnh báo",inconclusive:"Chưa đủ bằng chứng",error:"Lỗi kiểm chứng"};
const cameras: CameraChoice[] = [
  { id: "chase", label: "Bám sau ego", description: "Theo dõi cả ego và actor" },
  { id: "driver", label: "Tầm nhìn tài xế", description: "Quan sát từ phía trước xe ego" },
  { id: "top", label: "Từ trên xuống", description: "Theo dõi vị trí và làn đường" },
];
const simulatorOptions: SelectOption[] = [
  { value: "carla_opendrive", label: "CARLA (OpenDRIVE)", description: "Bản đồ nguồn của kịch bản · ba góc nhìn" },
  { value: "2d", label: "2D", description: "Đối chiếu quỹ đạo đã lưu" },
  { value: "esmini", label: "esmini", description: "Mở cửa sổ đồ họa trên máy này" },
];
const cameraOptions: SelectOption[] = cameras.map(camera => ({
  value: camera.id,
  label: camera.label,
  description: camera.description,
}));
const KEYBOARD_SEEK_SECONDS = 1;
const MAX_VIDEO_CACHE_JOBS = 8;
const videoCache = new Map<string, { view: CameraView; src: string }[]>();

function getCachedVideo(key: string) {
  const hit = videoCache.get(key);
  if (!hit) return null;
  videoCache.delete(key);
  videoCache.set(key, hit);
  return hit;
}

function putCachedVideo(key: string, clips: { view: CameraView; src: string }[]) {
  const prev = videoCache.get(key);
  if (prev) {
    prev.forEach(({ src }) => URL.revokeObjectURL(src));
    videoCache.delete(key);
  }
  videoCache.set(key, clips);
  while (videoCache.size > MAX_VIDEO_CACHE_JOBS) {
    const oldestKey = videoCache.keys().next().value;
    if (oldestKey === undefined) break;
    const evicted = videoCache.get(oldestKey);
    evicted?.forEach(({ src }) => URL.revokeObjectURL(src));
    videoCache.delete(oldestKey);
  }
}

function SpeedEvidence({ series }: { series: Record<string, number[][]> }) {
  const [actor, setActor] = useState("Ego");
  const rows = series[actor] ?? [];
  const maxT = Math.max(1, ...rows.map(row => row[0]));
  const maxV = Math.max(1, ...rows.flatMap(row => [row[1], row[2]]));
  const path = (column: number) => rows.map(row => `${40 + row[0]/maxT*500},${150-row[column]/maxV*120}`).join(" ");
  return <div className="physics-speed-chart">
    <label>Đối tượng biểu đồ <SelectBox ariaLabel="Đối tượng so tốc độ" value={actor} onChange={setActor} options={[{value:"Ego",label:"Ego"},{value:"Actor",label:"Đối tượng"}]} /></label>
    <p>Tốc độ (m/s): CARLA nét liền, esmini nét đứt. Thời gian tính theo giây kiểm chứng.</p>
    <svg viewBox="0 0 580 180" role="img" aria-label={`So sánh tốc độ ${actor} giữa CARLA và esmini`} style={{width:"100%",maxHeight:240}}>
      <path d="M40 20 V150 H550" fill="none" stroke="currentColor" />
      <polyline points={path(2)} fill="none" stroke="var(--muted)" strokeWidth="2" strokeDasharray="6 4" />
      <polyline points={path(1)} fill="none" stroke="var(--blue)" strokeWidth="2" />
      <text x="4" y="30" fill="currentColor" fontSize="12">{dec(maxV, 1)}</text><text x="25" y="155" fill="currentColor" fontSize="12">0</text>
      <text x="40" y="172" fill="currentColor" fontSize="12">0 s</text><text x="500" y="172" fill="currentColor" fontSize="12">{dec(maxT, 1)} s</text>
    </svg>
  </div>;
}

function carlaErrorMessage(message: string) {
  if (message.includes("Không kết nối được máy chủ CARLA")) {
    return "Worker không kết nối được máy chủ CARLA đã cấu hình. Kiểm tra CARLA_HOST/CARLA_PORT và log của dịch vụ CARLA.";
  }
  return message;
}

function ReviewVideo({ url, views, jobId }: { url: string; views: CameraView[]; jobId: string }) {
  const videos = useRef(new Map<CameraView, HTMLVideoElement>());
  const fullscreenPlayer = useRef<HTMLDivElement>(null);
  const enlargedPanel = useRef<HTMLElement>(null);
  const triggerButton = useRef<HTMLButtonElement | null>(null);
  const enlargedVideo = useRef<HTMLVideoElement>(null);
  const controlsTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const viewKey = views.join(",");
  const cacheKey = `${url}|${viewKey}`;
  const [enlargedView, setEnlargedView] = useState<CameraView | null>(null);
  const [sources, setSources] = useState<{ view: CameraView; src: string }[]>(() => getCachedVideo(cacheKey) ?? []);
  const [ready, setReady] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [layout, setLayout] = useState<"three" | "spotlight">("spotlight");
  const [mainView, setMainView] = useState<CameraView>(views[0] ?? "chase");
  const [rate, setRate] = useState(1);
  const [fullscreen, setFullscreen] = useState(false);
  const [fullscreenError, setFullscreenError] = useState("");
  const [shortcutHelpOpen, setShortcutHelpOpen] = useState(false);
  const [controlsVisible, setControlsVisible] = useState(true);
  const [duration, setDuration] = useState(0);
  const [time, setTime] = useState(0);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const enlargedSource = sources.find(clip => clip.view === enlargedView);
  const isEnlarged = enlargedView !== null;

  useEffect(() => {
    videos.current.forEach(video => { video.playbackRate = rate; });
    if (enlargedVideo.current) enlargedVideo.current.playbackRate = rate;
  }, [rate, sources, enlargedView]);

  useEffect(() => {
    const preview = enlargedVideo.current;
    const source = enlargedView && videos.current.get(enlargedView);
    if (!preview || !source || preview.readyState < 1) return;
    if (!playing || Math.abs(preview.currentTime - source.currentTime) > 0.12) {
      preview.currentTime = source.currentTime;
    }
    if (!playing) preview.pause();
  }, [time, playing, enlargedView]);

  useEffect(() => {
    if (playing) void enlargedVideo.current?.play().catch(() => {});
  }, [playing, enlargedView]);

  useEffect(() => {
    function updateFullscreen() {
      const active = document.fullscreenElement === fullscreenPlayer.current;
      setFullscreen(active);
    }
    document.addEventListener("fullscreenchange", updateFullscreen);
    return () => document.removeEventListener("fullscreenchange", updateFullscreen);
  }, []);

  useEffect(() => {
    if (isEnlarged) {
      enlargedPanel.current?.focus();
      const previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      return () => { document.body.style.overflow = previousOverflow; };
    }
  }, [isEnlarged]);

  useEffect(() => () => {
    if (controlsTimer.current) clearTimeout(controlsTimer.current);
  }, []);

  useEffect(() => {
    if (attempt === 0) {
      const cached = getCachedVideo(cacheKey);
      if (cached) {
        setSources(cached);
        return;
      }
    }
    const controller = new AbortController();
    const requested = viewKey.split(",").filter(Boolean) as CameraView[];
    // R63: máy chủ không trả lời sau 20 s thì dừng chờ và hiện nút thử lại, không để "Đang tải" mãi.
    let answered = 0;
    const timer = setTimeout(() => {
      if (answered < requested.length) {
        controller.abort();
        setError("Máy chủ chưa gửi video CARLA sau 20 giây. Kiểm tra trạng thái dịch vụ ở chân thanh bên rồi thử lại.");
      }
    }, 20000);
    Promise.all(requested.map(async view => {
      const response = await fetch(url + "?view=" + view, {
        credentials: "same-origin",
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Video unavailable");
      answered += 1;
      return { view, blob: await response.blob() };
    })).then(clips => {
      if (controller.signal.aborted) return;
      const next = clips.map(({ view, blob }) => ({ view, src: URL.createObjectURL(blob) }));
      putCachedVideo(cacheKey, next);
      setSources(next);
    }).catch(() => {
      if (!controller.signal.aborted) {
        controller.abort();
        setError("Không tải được video CARLA.");
      }
    });
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [url, viewKey, cacheKey, attempt]);

  function pause() {
    videos.current.forEach(video => video.pause());
    setPlaying(false);
    setControlsVisible(true);
    if (controlsTimer.current) clearTimeout(controlsTimer.current);
  }

  function seek(value: number) {
    videos.current.forEach(video => { video.currentTime = value; });
    setTime(value);
  }

  async function play() {
    if (playing) { pause(); return; }
    if (time >= duration) seek(0);
    try {
      await Promise.all([...videos.current.values()].map(video => video.play()));
      setPlaying(true);
    } catch {
      pause();
      setError("Không phát được các video cùng lúc.");
    }
  }

  function updateTime(master: HTMLVideoElement) {
    const current = Math.min(master.currentTime, duration);
    setTime(current);
    if (current >= duration) { pause(); return; }
    if (master.paused || master.seeking) return;
    for (const video of videos.current.values()) {
      if (video !== master && !video.seeking && Math.abs(video.currentTime - current) > 0.12) {
        video.currentTime = current;
      }
    }
  }

  function checkReady() {
    const group = [...videos.current.values()];
    if (group.length !== sources.length || group.some(video => video.readyState < 2)) return;
    const limit = Math.min(...group.map(video => video.duration));
    if (!Number.isFinite(limit) || limit <= 0) return;
    setDuration(limit);
    setReady(true);
  }

  function cycleAngle() {
    if (sources.length < 2) return;
    const index = sources.findIndex(clip => clip.view === enlargedView);
    setEnlargedView(sources[(index + 1 + sources.length) % sources.length].view);
  }

  const revealControls = useCallback(() => {
    setControlsVisible(true);
    if (controlsTimer.current) clearTimeout(controlsTimer.current);
    if (!playing || !isEnlarged) return;
    controlsTimer.current = setTimeout(() => {
      const activeElement = document.activeElement;
      if (activeElement instanceof HTMLElement && activeElement.closest(".carla-overlay-header, .carla-player-controls")) return;
      if (!shortcutHelpOpen) setControlsVisible(false);
    }, 2600);
  }, [playing, isEnlarged, shortcutHelpOpen]);

  useEffect(() => {
    if (playing && isEnlarged) revealControls();
    else {
      if (controlsTimer.current) clearTimeout(controlsTimer.current);
      setControlsVisible(true);
    }
    return () => { if (controlsTimer.current) clearTimeout(controlsTimer.current); };
  }, [isEnlarged, playing, revealControls]);

  function openEnlarged(view: CameraView, trigger: HTMLButtonElement) {
    const player = fullscreenPlayer.current;
    if (!player) return;
    triggerButton.current = trigger;
    setEnlargedView(view);
    let helpWasSeen = false;
    try { helpWasSeen = window.sessionStorage.getItem("scenariominer-camera-shortcuts-seen") === "true"; } catch {}
    setShortcutHelpOpen(!helpWasSeen);
    setControlsVisible(true);
    setFullscreenError("");
    if (!document.fullscreenEnabled || typeof player.requestFullscreen !== "function") {
      setFullscreenError("Trình duyệt không cấp fullscreen cho trang này. Khung xem vẫn phủ cửa sổ.");
      return;
    }
    void player.requestFullscreen().catch(() => {
      setFullscreenError("Trình duyệt từ chối fullscreen. Khung xem vẫn phủ cửa sổ; hãy mở ScenarioMiner trong tab riêng.");
    });
  }

  function closeDialog() {
    const player = fullscreenPlayer.current;
    setEnlargedView(null);
    if (document.fullscreenElement === player) void document.exitFullscreen();
    window.requestAnimationFrame(() => {
      if (triggerButton.current?.isConnected) triggerButton.current.focus();
    });
  }

  function closeShortcutHelp() {
    setShortcutHelpOpen(false);
    try { window.sessionStorage.setItem("scenariominer-camera-shortcuts-seen", "true"); } catch {}
    revealControls();
  }

  async function toggleFullscreen() {
    const player = fullscreenPlayer.current;
    if (!player) return;
    if (document.fullscreenElement === player) {
      await document.exitFullscreen().catch(() => setFullscreenError("Không thoát được fullscreen. Nhấn Esc để tiếp tục."));
      return;
    }
    if (!document.fullscreenEnabled || typeof player.requestFullscreen !== "function") {
      setFullscreenError("Trình duyệt không cấp fullscreen cho trang này. Khung xem vẫn phủ cửa sổ.");
      return;
    }
    await player.requestFullscreen().then(() => setFullscreenError("")).catch(() => {
      setFullscreenError("Trình duyệt từ chối fullscreen. Khung xem vẫn phủ cửa sổ; hãy mở ScenarioMiner trong tab riêng.");
    });
  }

  function handleViewerKeyDown(event: ReactKeyboardEvent<HTMLElement>) {
    if (event.key === "Tab") {
      const controls = [...(enlargedPanel.current?.querySelectorAll<HTMLElement>(
        "button:not(:disabled), input:not(:disabled), [tabindex]:not([tabindex='-1'])",
      ) ?? [])];
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && (document.activeElement === first || document.activeElement === enlargedPanel.current)) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
      return;
    }
    if (event.key === "Escape") {
      if (document.fullscreenElement !== fullscreenPlayer.current) {
        event.preventDefault();
        closeDialog();
      }
      return;
    }
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (
      target.isContentEditable || target.tagName === "TEXTAREA" || target.tagName === "SELECT" ||
      (target instanceof HTMLInputElement && target.type !== "range")
    )) return;

    if (event.code === "Space") {
      if (target instanceof HTMLButtonElement && !target.hasAttribute("data-playback-toggle")) return;
      event.preventDefault();
      if (!event.repeat && ready) void play();
    } else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      if (!ready) return;
      const offset = event.key === "ArrowRight" ? KEYBOARD_SEEK_SECONDS : -KEYBOARD_SEEK_SECONDS;
      seek(Math.max(0, Math.min(duration, time + offset)));
    } else if (event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (!event.repeat) cycleAngle();
    }
  }

  if (error) return <div className="review-video-empty">
    <p role="alert">{error}</p>
    <button className="secondary" onClick={() => {
      pause(); setSources([]); setReady(false); setTime(0); setError(""); setAttempt(value => value + 1);
    }}>Thử lại</button>
  </div>;
  if (!sources.length) return <div className="review-video-empty" role="status">Đang tải video CARLA…</div>;

  const controls = <MediaTimeline time={time} duration={duration} playing={playing} ready={ready}
    rate={rate} onRate={setRate} label="Thời gian trình chiếu CARLA"
    onPlay={() => void play()} onSeek={value => { pause(); seek(value); }} />;

  return <div className="review-video-frame" ref={fullscreenPlayer}>
    <div className="carla-main-player" aria-hidden={isEnlarged} inert={isEnlarged}>
      <div className="carla-presentation-heading">
        <b title={`Job CARLA ${jobId}`}>Trình chiếu CARLA · {jobId.slice(0, 8)}</b>
        {sources.length > 1 && <div className={`camera-layout-tools camera-layout-pill ${layout === "spotlight" ? "is-spotlight" : ""}`} role="group" aria-label="Bố cục camera">
        <button type="button" aria-pressed={layout === "three"} onClick={() => setLayout("three")}>Ba góc đều</button>
        <button type="button" aria-pressed={layout === "spotlight"} onClick={() => setLayout("spotlight")}>Một góc lớn</button>
        </div>}
      </div>
      <div className={`carla-screening-grid ${layout === "spotlight" && sources.length > 1 ? "camera-spotlight" : ""} ${sources.length === 2 ? "camera-two" : ""}`}>
        {sources.map(({ view, src }, index) => <figure key={view}
          className={view === mainView ? "camera-main" : "camera-side"}
          style={layout === "spotlight" && sources.length > 1 ? { gridArea: view === mainView ? "main" : `side${sources.filter(clip => clip.view !== mainView).findIndex(clip => clip.view === view) + 1}` } : undefined}>
          <figcaption>{cameras.find(item => item.id === view)?.label}</figcaption>
          <div className="carla-preview">
            <video src={src} muted playsInline preload="auto"
              aria-label={cameras.find(item => item.id === view)?.label}
              ref={video => { if (video) videos.current.set(view, video); else videos.current.delete(view); }}
              onLoadedData={checkReady}
              onTimeUpdate={index === 0 ? event => updateTime(event.currentTarget) : undefined}
              onEnded={pause}
              onError={() => { pause(); setError("Không giải mã được video CARLA."); }} />
            {layout === "spotlight" && view !== mainView && <button type="button" className="carla-promote"
              aria-label={`Đặt ${cameras.find(item => item.id === view)?.label} làm góc chính`}
              title="Bấm để xem ở góc lớn" onClick={() => setMainView(view)}><span>Đặt làm góc chính</span></button>}
            <button className="carla-enlarge" type="button"
              aria-label={`Phóng to · ${cameras.find(item => item.id === view)?.label}`}
              title="Toàn màn hình"
              onClick={event => openEnlarged(view, event.currentTarget)}>
              <PlayerIcon kind="expand" />
            </button>
          </div>
        </figure>)}
      </div>
      {!ready && <p role="status">Đang chuẩn bị trình chiếu…</p>}
      {controls}
    </div>
    {isEnlarged && <section className={`carla-enlarged ${playing && !controlsVisible ? "controls-hidden" : ""}`} ref={enlargedPanel}
      role="dialog" aria-modal="true" aria-labelledby="carla-enlarged-title"
      aria-describedby={shortcutHelpOpen ? "carla-shortcut-help" : undefined} tabIndex={-1}
      onKeyDown={handleViewerKeyDown} onMouseMove={revealControls} onFocusCapture={revealControls}>
      <div className="carla-enlarged-stage">
        {enlargedSource && <video key={enlargedSource.view} ref={enlargedVideo}
          src={enlargedSource.src} muted playsInline
          aria-label={cameras.find(item => item.id === enlargedSource.view)?.label}
          onLoadedMetadata={event => {
            event.currentTarget.playbackRate = rate;
            const source = videos.current.get(enlargedSource.view);
            if (source) event.currentTarget.currentTime = source.currentTime;
            if (playing) void event.currentTarget.play().catch(() => {});
          }} />}
      </div>
      <header className="carla-overlay-header" inert={playing && !controlsVisible}>
        <div className="carla-overlay-heading">
          <h2 id="carla-enlarged-title">CARLA · {cameras.find(item => item.id === enlargedView)?.label}</h2>
          <nav className="carla-angle-tabs" aria-label="Góc nhìn CARLA" role="tablist">
            {sources.map(({ view }) => <button className={view === enlargedView ? "primary" : "secondary"}
              type="button" role="tab" key={view} aria-selected={view === enlargedView} onClick={() => setEnlargedView(view)}>
              {cameras.find(item => item.id === view)?.label}
            </button>)}
          </nav>
        </div>
        <div className="carla-player-actions">
          <button className="secondary" type="button" aria-expanded={shortcutHelpOpen}
            aria-controls="carla-shortcut-help" onClick={() => shortcutHelpOpen ? closeShortcutHelp() : setShortcutHelpOpen(true)}>Phím tắt</button>
          <button className="secondary" type="button" onClick={() => void toggleFullscreen()}>{fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}</button>
          <button className="secondary player-icon-button" type="button" title="Đóng trình chiếu" aria-label="Đóng trình chiếu" onClick={closeDialog}><PlayerIcon kind="close" /></button>
        </div>
      </header>
      {shortcutHelpOpen && <aside className="carla-shortcut-panel" id="carla-shortcut-help" aria-label="Phím tắt trình chiếu">
        <div className="carla-shortcut-heading"><b>Phím tắt trình chiếu</b><button type="button" aria-label="Đóng hướng dẫn phím tắt" onClick={closeShortcutHelp}>×</button></div>
        <div className="carla-shortcut-row"><kbd>SPACE</kbd><span>Phát hoặc tạm dừng</span></div>
        <div className="carla-shortcut-row"><kbd>←</kbd><span>Tua lùi 1 giây</span></div>
        <div className="carla-shortcut-row"><kbd>→</kbd><span>Tua tiến 1 giây</span></div>
        <div className="carla-shortcut-row"><kbd>K</kbd><span>Đổi góc nhìn</span></div>
        <p>Esc thoát toàn màn hình trước, nhấn lần nữa để đóng trình chiếu.</p>
      </aside>}
      {fullscreenError && <p className="carla-fullscreen-error" role="status">{fullscreenError}</p>}
      <div className="carla-player-controls" inert={playing && !controlsVisible}>{controls}</div>
    </section>}
  </div>;
}

/** R59: loại tình huống chưa có bản CARLA. */
const CARLA_UNSUPPORTED = new Set(["oncoming_intrusion"]);

export default function ReviewSimulator({ scenarioId, isMock, request, api, eventType }: {
  scenarioId: string;
  isMock: boolean;
  eventType?: string;
  request: (url: string, init?: RequestInit) => Promise<unknown>;
  api: string;
}) {
  const carlaUnsupported = CARLA_UNSUPPORTED.has(eventType ?? "");
  const [view, setView] = useState<View>(carlaUnsupported ? "2d" : "carla_opendrive");
  const viewOptions = carlaUnsupported
    ? simulatorOptions.map(option => option.value === "carla_opendrive" ? { ...option, description: "Chưa có bản CARLA cho loại này" } : option)
    : simulatorOptions;
  const [camera, setCamera] = useState<CameraView>("chase");
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(!isMock);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const endpoint = "/scenarios/" + scenarioId + "/review-simulations";
  const isCarlaView = view === "carla_opendrive";
  const carlaSimulator: "carla_opendrive" = "carla_opendrive";
  const result = isCarlaView && job?.simulator === view ? job : null;
  const active = result?.status === "queued" || result?.status === "running";
  const activeId = active && result ? result.id : "";
  const availableViews = result?.available_views ?? (result?.status === "succeeded" ? ["chase"] : []);
  const screeningViews = cameras.map(item => item.id).filter(id => availableViews.includes(id));

  useEffect(() => {
    if (isMock || !isCarlaView) return;
    let mounted = true;
    setLoading(true);
    setJob(null);
    request(endpoint + "/latest?simulator=" + carlaSimulator).then(data => {
      if (!mounted) return;
      setJob((data as Job | null) ?? null);
    }).catch(() => {
      if (mounted) setError("Không tải được lần mô phỏng gần nhất.");
    }).finally(() => {
      if (mounted) setLoading(false);
    });
    return () => { mounted = false; };
  }, [endpoint, isMock, isCarlaView, carlaSimulator, request]);

  useEffect(() => {
    if (!activeId) return;
    let mounted = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const current = await request(endpoint + "/" + activeId) as Job;
        if (!mounted) return;
        setJob(current);
        setError("");
        if (current.status === "queued" || current.status === "running") timer = setTimeout(poll, 1000);
      } catch {
        if (!mounted) return;
        setError("Mất kết nối khi đọc kết quả. Đang thử lại…");
        timer = setTimeout(poll, 2500);
      }
    }
    timer = setTimeout(poll, 750);
    return () => { mounted = false; clearTimeout(timer); };
  }, [activeId, endpoint, request]);

  async function start() {
    setError("");
    setStarting(true);
    try {
      const next = await request(endpoint, {
        method: "POST",
        body: JSON.stringify({ simulator: carlaSimulator }),
      }) as Job;
      setJob(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      try {
        const latest = await request(endpoint + "/latest?simulator=" + carlaSimulator) as Job | null;
        if (latest?.status === "queued" || latest?.status === "running") setJob(latest);
      } catch {
        // Keep the original error visible.
      }
    } finally {
      setStarting(false);
    }
  }

  async function openEsmini() {
    setError("");
    setNotice("");
    setStarting(true);
    try {
      const archive = await fetch(api + "/scenarios/" + scenarioId + "/download", {
        credentials: "same-origin",
      });
      if (!archive.ok) throw new Error("Không tải được gói scenario để mở bằng esmini.");
      const response = await fetch("http://127.0.0.1:8765/launch?camera=" + camera, {
        method: "POST",
        headers: { "Content-Type": "application/zip" },
        body: await archive.arrayBuffer(),
      });
      if (response.ok) {
        setNotice("Đã mở esmini ở góc " + cameras.find(item => item.id === camera)?.label +
          ". Dùng phím điều khiển native trong cửa sổ.");
      } else if (response.status === 409) setError("Đóng cửa sổ esmini đang mở rồi thử lại.");
      else if (response.status === 401) setError("Phiên đăng nhập không hợp lệ. Chọn lại tài khoản rồi thử lại.");
      else setError("Không mở được kịch bản. Kiểm tra cửa sổ PowerShell đang chạy launcher esmini.");
    } catch {
      // Launcher chạy trên chính máy người duyệt (127.0.0.1 là đúng thiết kế); lỗi ở đây là launcher chưa chạy.
      setError("Không kết nối được launcher esmini trên máy này. Chạy scripts/esmini_launcher.ps1 trên máy bạn rồi thử lại, hoặc xem bằng 2D hay CARLA.");
    } finally {
      setStarting(false);
    }
  }

  if (isMock) return <p className="muted">Run mock không có file để chạy mô phỏng.</p>;

  return (
    <section className="review-sim" aria-label="Mô phỏng kịch bản đang duyệt">
      <div className="review-sim-toolbar">
        <label className="review-control">
          <span>Trình mô phỏng</span>
          <SelectBox ariaLabel="Trình mô phỏng" value={view} options={viewOptions}
            className="selectbox--review" disabled={starting}
            onChange={value => { setView(value as View); setError(""); setNotice(""); }} />
        </label>
        {view === "esmini" && <label className="review-control camera-control">
          <span>Góc nhìn</span>
          <SelectBox ariaLabel="Góc nhìn" value={camera} options={cameraOptions}
            className="selectbox--review" disabled={starting}
            onChange={value => { setCamera(value as CameraView); setError(""); setNotice(""); }} />
        </label>}
        {isCarlaView && <button className="primary review-run-button"
          disabled={carlaUnsupported || loading || starting || result?.status === "running"} onClick={() => void start()}>
          {result?.status === "queued"
            ? (result.priority ? "Đã yêu cầu ưu tiên" : "Ưu tiên xem ca này")
            : result?.status === "succeeded" || result?.status === "failed"
              ? `Chạy lại ${names[carlaSimulator]}`
              : `Chạy ${names[carlaSimulator]}`}
        </button>}
        {view === "esmini" && <button className="primary review-run-button" disabled={starting}
          onClick={() => void openEsmini()}>
          Mở esmini
        </button>}
      </div>

      {view === "2d" && <SimReplay scenarioId={scenarioId} reloadKey="review" request={request} isMock={false} />}
      {view === "carla_opendrive" && <div className="review-sim-note" role="note">
        {carlaUnsupported ? "Chưa có bản CARLA cho loại này. Dùng 2D hoặc esmini để xem kịch bản."
          : "CARLA dựng từ file .xodr của kịch bản. Kịch bản AV2 mới dùng mạng đường trích từ log; kịch bản cũ hoặc biến thể có thể dùng đường thẳng. Phạm vi đường theo dữ liệu nguồn, không tự kéo dài. Video cũ giữ nguyên; bấm chạy lại để tạo video với bản render mới."}
      </div>}
      {view === "esmini" && <div className="review-sim-note" role="status">
        {notice || "Viewer esmini mở ở trạng thái tạm dừng. Nhấn Space để chạy; dùng phím điều khiển native trong cửa sổ để đổi góc và phát lại."}
      </div>}
      {active && result && <p className="review-job-status" role="status">
        <span className="spinner" aria-hidden="true" />
        {(result.status === "queued" ? "Đang chờ " : "Đang chạy ") + names[result.simulator] +
          " · một job ghi ba góc camera…"}
      </p>}
      {(error || (isCarlaView && result?.error)) && <p className="error" role="alert">{carlaErrorMessage(error || result?.error || "")}</p>}
      {isCarlaView && result?.status === "succeeded" && (
        screeningViews.length ? <>
          {screeningViews.length < 3 && <p className="muted">Job cũ có ít góc hơn. Chạy lại CARLA để ghi đủ ba góc.</p>}
          <ReviewVideo key={result.id} jobId={result.id} url={api + endpoint + "/" + result.id + "/video"} views={screeningViews} />
          {result.physics_result?.violations?.filter(item => item.code === "TRACKING_ERROR").map((item, index) =>
            <p role="status" key={index}>{item.actor === "Ego" ? "Ego" : "Đối tượng"} lệch tốc độ so với esmini từ {dec(item.t, 2)} đến {dec((item.end_time ?? item.t), 2)} s, lệch lớn nhất {dec(Math.abs(item.value ?? 0), 2)} m/s.</p>)}
          <details className="review-validation-details">
            <summary>Kiểm chứng thực hiện · {names[carlaSimulator]} · {result.physics_result ? (physicsStatuses[result.physics_result.status] ?? "Chưa có kết luận") : "Job cũ chưa ghi dữ liệu kiểm chứng"}</summary>
            <p>Job {result.id.slice(0,8)} · {result.map_name ?? "OpenDriveMap"} · Bộ ngưỡng {result.physics_result?.version ?? "—"}. Chạy trực tiếp trên OpenDRIVE nguồn của kịch bản. Cảnh báo không chặn duyệt.</p>
            {result.physics_result?.reason && <p>{result.physics_result.reason}</p>}
            {result.physics_result?.physics_status && <p>Chuyển động CARLA · {physicsStatuses[result.physics_result.physics_status] ?? "Chưa đủ dữ liệu"}.
              Độ bám tốc độ esmini · {physicsStatuses[result.physics_result.tracking_status ?? "inconclusive"] ?? "Chưa đủ dữ liệu"}.</p>}
            {!!Object.keys(result.physics_result?.speed_series ?? {}).length && <SpeedEvidence series={result.physics_result?.speed_series ?? {}} />}
            {!!Object.keys(result.physics_result?.comparison ?? {}).length && <table><thead><tr><th>Đối tượng</th><th>RMS lệch tốc độ (m/s)</th><th>Lệch lớn nhất (m/s)</th></tr></thead><tbody>{Object.entries(result.physics_result?.comparison ?? {}).map(([role, values])=><tr key={role}><td>{role === "Ego" ? "Ego" : "Đối tượng"}</td><td>{values.speed_rms}</td><td>{values.speed_max_abs}</td></tr>)}</tbody></table>}
            <ul>{result.physics_result?.violations?.map((item,index)=><li key={index}>{item.code === "TRACKING_ERROR" ? "Lệch tốc độ so với esmini" : item.code} · {item.actor} · {dec(item.t, 2)}{item.end_time != null && `–${dec(item.end_time, 2)}`} s{item.value != null && ` · ${Math.abs(item.value)} ${item.unit ?? ""}`}{item.limit != null && ` (ngưỡng ${item.limit})`}</li>)}</ul>
          </details>
        </> : <p role="status">Job không còn video. Chạy lại {names[carlaSimulator]} để ghi hình.</p>
      )}
      {isCarlaView && !loading && !active && !result && !error && <div className="review-video-empty review-idle" role="status">
        <b>Chưa có video {names[carlaSimulator]} cho kịch bản này</b>
        <span>Bấm <b>Chạy {names[carlaSimulator]}</b> để quay video ba góc, mất vài phút. Muốn xem ngay thì dùng 2D.</span>
        <button type="button" className="secondary" onClick={() => { setView("2d"); setError(""); setNotice(""); }}>Xem 2D ngay</button>
      </div>}
      {isCarlaView && result?.status === "failed" && result.error && (
        <div className="review-sim-note review-sim-warning">
          Job chưa tạo được video. Sửa nguyên nhân rồi chạy lại {names[carlaSimulator]}.
        </div>
      )}
    </section>
  );
}
