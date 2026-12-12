"use client";

import { useState } from "react";
import PlayerIcon from "./PlayerIcon";

/** Số thập phân kiểu Việt Nam (dấu phẩy) cho chữ hiển thị; tọa độ SVG vẫn dùng toFixed. */
const dec = (value: number, digits: number) => value.toFixed(digits).replace(".", ",");

/** R63: `band` tô vùng sự kiện (giây trong kịch bản); `logOffset` = thời điểm trong log ứng với t = 0. */
export type EventBand = { start: number; end: number; logOffset: number };

export default function MediaTimeline({ time, duration, playing, ready = true, rate, onRate, onPlay, onSeek, label, band }: {
  time: number; duration: number; playing: boolean; ready?: boolean; rate: number;
  onRate: (rate: number) => void; onPlay: () => void; onSeek: (time: number) => void; label: string; band?: EventBand;
}) {
  const bandStart = band && duration > 0 ? Math.max(0, Math.min(100, band.start / duration * 100)) : 0;
  const bandEnd = band && duration > 0 ? Math.max(0, Math.min(100, band.end / duration * 100)) : 0;
  const [hover, setHover] = useState<number | null>(null);
  const [focused, setFocused] = useState(false);
  const ended = duration > 0 && time >= duration - 0.02 && !playing;
  const action = playing ? "Tạm dừng" : ended ? "Phát lại" : "Phát";
  const progress = duration > 0 ? Math.max(0, Math.min(100, time / duration * 100)) : 0;
  const preview = hover ?? (focused ? time : null);
  return <div className="sim-controls media-timeline">
    <div className="timeline-track" onPointerLeave={() => setHover(null)}>
      {band && bandEnd > bandStart && <span className="timeline-event-band" aria-hidden="true"
        style={{ left: `${bandStart}%`, width: `${bandEnd - bandStart}%` }} title="Đoạn sự kiện" />}
      {preview !== null && ready && <span className="timeline-tooltip" aria-hidden="true"
        style={{ left: `${Math.max(5, Math.min(95, duration > 0 ? preview / duration * 100 : 0))}%` }}>{dec(preview, 2)} s</span>}
      <input type="range" min={0} max={duration} step={0.01} value={time} disabled={!ready}
        aria-label={label} aria-valuetext={`${dec(time, 2)} trên ${dec(duration, 2)} giây`}
        style={{ backgroundSize: `${progress}% 100%` }}
        onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
        onPointerMove={event => {
          const rect = event.currentTarget.getBoundingClientRect();
          setHover(Math.max(0, Math.min(duration, (event.clientX - rect.left) / rect.width * duration)));
        }} onChange={event => onSeek(Number(event.target.value))} />
    </div>
    <div className="timeline-transport">
      <button type="button" className="primary player-icon-button" data-playback-toggle
        aria-label={action} title={action} disabled={!ready} onClick={onPlay}>
        <PlayerIcon kind={playing ? "pause" : ended ? "replay" : "play"} />
      </button>
      <span className="sim-time"><b>{dec(time, 2)}</b><span> / {dec(duration, 2)} s trong kịch bản</span>
        {band && <small className="sim-time-log">= {dec((time + band.logOffset), 2)} s trong log</small>}</span>
      {ended && <span className="timeline-ended">Đã kết thúc</span>}
      <div className="playback-rates playback-rate-pill" data-rate={rate} data-disabled={!ready} role="group" aria-label="Tốc độ phát">
        {[0.5, 1, 2].map(value => <button type="button" key={value} disabled={!ready}
          aria-label={`Tốc độ ${value} lần`} aria-pressed={rate === value} title={`Phát ở tốc độ ${value}×`}
          onClick={() => onRate(value)}>{value}×</button>)}
      </div>
    </div>
  </div>;
}
