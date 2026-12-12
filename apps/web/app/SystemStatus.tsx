"use client";

import { useEffect, useState } from "react";

type Service = { status: string; checked_at: string | null };
const serviceLabels: Record<string, string> = { responding: "Có heartbeat", connected: "RPC đã phản hồi", unavailable: "Không kết nối được", no_heartbeat: "Chưa nhận heartbeat", disabled: "Chưa bật CARLA review", unknown: "Không lấy được trạng thái" };

export default function SystemStatus({ api }: { api: string }) {
  const [health, setHealth] = useState<{ api: "checking" | "ok" | "unavailable"; mode: string }>({ api: "checking", mode: "" });
  const [services, setServices] = useState<Record<string, Service> | null>(null);

  useEffect(() => {
    let active = true;
    let controller: AbortController | undefined;
    const check = async () => {
      controller = new AbortController();
      const timeout = setTimeout(() => controller?.abort(), 5000);
      try {
        const base = api.replace(/\/api\/v1\/?$/, "");
        const response = await fetch(base + "/health", { signal: controller.signal, cache: "no-store" });
        const data = await response.json();
        if (!response.ok || data.status !== "ok") throw new Error("Health check failed");
        if (active) setHealth({ api: "ok", mode: data.pipeline_mode === "real" ? "Dữ liệu thật" : data.pipeline_mode === "mock" ? "Demo (mock)" : "Chưa xác định" });
        try {
          const statusResponse = await fetch(base + "/health/services", { signal: controller.signal, cache: "no-store" });
          if (!statusResponse.ok) throw new Error("Service health unavailable");
          const status = await statusResponse.json();
          if (active) setServices(status);
        } catch {
          if (active) setServices({ worker: { status: "unknown", checked_at: null }, carla: { status: "unknown", checked_at: null } });
        }
      } catch {
        if (active) setHealth({ api: "unavailable", mode: "Chưa xác định" });
        if (active) setServices(null);
      } finally {
        clearTimeout(timeout);
      }
    };
    void check();
    const timer = setInterval(() => void check(), 10000);
    return () => { active = false; controller?.abort(); clearInterval(timer); };
  }, [api]);

  const serviceStates = ["worker", "carla"].map(key => services?.[key]?.status).filter(Boolean) as string[];
  const tone = health.api === "unavailable" ? "is-down"
    : health.api === "checking" ? "is-checking"
    : serviceStates.some(state => state === "unavailable" || state === "no_heartbeat") ? "is-warn"
    // Chỉ xanh khi worker và CARLA đều đã xác nhận; trạng thái chưa rõ giữ màu trung tính.
    : serviceStates.length === 2 && serviceStates.every(state => ["responding", "connected", "disabled"].includes(state)) ? "is-ok" : "is-checking";
  return <details className="side-bottom system-status" onKeyDown={event => {
    if (event.key === "Escape") {
      event.currentTarget.open = false;
      event.currentTarget.querySelector("summary")?.focus();
    }
  }}>
    <summary title="Trạng thái hệ thống">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h4l3-7 4 14 3-7h4" /></svg>
      <span>Trạng thái hệ thống</span>
      <i className={`status-dot ${tone}`} aria-hidden="true" />
      {health.api === "unavailable" && <b className="system-status-warning" aria-label="Không xác nhận được kết nối API">!</b>}
      <svg className="system-status-chevron" viewBox="0 0 20 20" aria-hidden="true"><path d="m6 12 4-4 4 4" /></svg>
    </summary>
    <div className="system-status-panel">
      <h2>Trạng thái hệ thống</h2>
      <dl>
        <div><dt>API</dt><dd>{health.api === "ok" ? "Đã phản hồi" : health.api === "checking" ? "Đang kiểm tra…" : "Không xác nhận được kết nối"}</dd></div>
        <div><dt>Chế độ pipeline</dt><dd>{health.mode || "Đang kiểm tra…"}</dd></div>
        {[["worker", "Worker"], ["carla", "CARLA"]].map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{services?.[key] ? serviceLabels[services[key].status] || serviceLabels.unknown : health.api === "checking" ? "Đang kiểm tra…" : serviceLabels.unknown}{services?.[key]?.checked_at && <time className="service-checked-at" dateTime={services[key].checked_at!}>{new Date(services[key].checked_at!).toLocaleTimeString("vi-VN")}</time>}</dd></div>)}
      </dl>
    </div>
  </details>;
}
