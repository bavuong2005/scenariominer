"use client";

import { useState } from "react";

const cases = [
  { id: "cut_in", label: "Cut-in", source: "SCN-7639-014" },
  { id: "hard_braking", label: "Phanh gấp", source: "SCN-7639-013" },
  { id: "pedestrian_crossing", label: "Người đi bộ băng ngang", source: "SCN-7639-001" },
] as const;

export default function CarlaDemo() {
  const [selected, setSelected] = useState<(typeof cases)[number]>(cases[0]);
  const [playing, setPlaying] = useState(false);
  const [mediaError, setMediaError] = useState(false);
  const media = `/carla-demo/${selected.id}`;

  return (
    <section className="card carla-demo" aria-labelledby="carla-demo-title">
      <div className="demo-heading">
        <div>
          <h2 id="carla-demo-title">Demo mô phỏng CARLA</h2>
          <p className="muted">Video ghi sẵn từ Town05 · Ca nguồn {selected.source}.</p>
        </div>
        <span className="badge">VIDEO DEMO QUAY SẴN</span>
      </div>
      <div className="actions" role="group" aria-label="Chọn tình huống demo">
        {cases.map(item => (
          <button key={item.id} className={item.id === selected.id ? "primary" : "secondary"}
            aria-pressed={item.id === selected.id}
            onClick={() => {
              setSelected(item);
              setPlaying(false);
              setMediaError(false);
            }}>
            {item.label}
          </button>
        ))}
      </div>
      <div className="actions">
        <button className="primary" onClick={() => {
          setMediaError(false);
          setPlaying(value => !value);
        }}>
          {playing ? "Đóng video" : "Xem mô phỏng CARLA"}
        </button>
        <a className="link" href={`${media}.zip`} download>Tải kịch bản CARLA (.zip)</a>
      </div>
      {playing && <video key={selected.id} src={`${media}.mp4`}
        aria-label={`Mô phỏng CARLA: ${selected.label}`}
        controls autoPlay muted playsInline onError={() => setMediaError(true)} />}
      {mediaError && <p role="alert">Không tải được video demo CARLA. Hãy tải lại trang và thử lại.</p>}
    </section>
  );
}
