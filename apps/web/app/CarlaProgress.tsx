"use client";

import { useEffect, useState } from "react";

type Progress = {
  phase: string;
  eligible: number;
  skipped: number;
  queued: number;
  running: number;
  completed: number;
  media_ready: number;
  not_requested: number;
  validation: Record<string, number>;
};

export default function CarlaProgress({ runId, request }: {
  runId: string;
  request: (url: string, init?: RequestInit) => Promise<any>;
}) {
  const [progress, setProgress] = useState<Progress | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    setProgress(null);
    async function poll() {
      try {
        const result = await request("/runs/" + runId + "/carla-progress");
        if (!disposed) { setProgress(result); setError(""); }
      } catch {
        if (!disposed) setError("Không tải được tiến độ hậu kiểm CARLA.");
      } finally {
        if (!disposed) timer = setTimeout(poll, 5000);
      }
    }
    void poll();
    return () => { disposed = true; clearTimeout(timer); };
  }, [runId, request]);
  if (error) return <p role="status">{error}</p>;
  if (!progress) return <p role="status">Đang tải tiến độ CARLA…</p>;
  if (progress.phase === "town05_admission") return <p className="muted" role="status">Town05 preflight đang chạy.</p>;
  if (progress.phase === "preflight_failed") return <p className="muted" role="status">Run thất bại trước khi hoàn tất Town05 preflight.</p>;
  if (progress.phase === "review_on_demand") return <div className="carla-progress" role="status">
    <h3>Town05 preflight hoàn tất · video theo yêu cầu</h3>
    <Readouts items={[["Job CARLA đã xử lý", progress.completed], ["Đang chạy", progress.running], ["Đang chờ", progress.queued], ["Chưa yêu cầu render", progress.not_requested]]} />
  </div>;
  return <div className="carla-progress" aria-label="Tiến độ hậu kiểm CARLA">
    <h3>{progress.phase === "esmini" ? "CARLA chờ giai đoạn esmini hoàn tất" : "Video và kiểm chứng CARLA"}</h3>
    <Readouts items={[["Ca đã xử lý", `${progress.completed}/${progress.eligible}`], ["Đang chạy", progress.running], ["Đang chờ", progress.queued], ["Video sẵn sàng", progress.media_ready], ["Chưa đủ điều kiện", progress.skipped]]} />
    <Readouts items={[["Đạt kiểm chứng", progress.validation.passed ?? 0], ["Cảnh báo", progress.validation.warning ?? 0], ["Thiếu bằng chứng", progress.validation.inconclusive ?? 0], ["Lỗi kiểm chứng", progress.validation.error ?? 0]]} />
  </div>;
}

/** Ô số đo: nhãn nhỏ phía trên, giá trị chữ đơn cách. */
export function Readouts({ items }: { items: [string, number | string][] }) {
  return <dl className="readouts">
    {items.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>;
}
