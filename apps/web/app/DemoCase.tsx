"use client";

import { useCallback, useEffect, useState } from "react";
import SimReplay from "./SimReplay";
import ThemeToggle from "./ThemeToggle";
import { BrandMark, TypeGlyph } from "./TypeGlyph";

/** R64: ca mẫu chỉ đọc. Đọc tệp tĩnh trong /demo, không gọi API, không có nút sửa, gửi duyệt hay tải. */
type Parameter = { key: string; label: string; unit: string; observed: number; range_min: number; range_max: number };
type Case = {
  code: string; event_type: string; scene_id: string; dataset: string; licence: string; detector_version: string;
  start_time: number; end_time: number; clip_start: number; xml_status: string; sim_status: string;
  rmse_longitudinal: number; rmse_lateral: number; conflict_level: string | null; physics_status: string;
  ego_is_proxy: boolean; parameters: Parameter[];
};

const FILES: Record<string, string> = { trajectory: "/demo/trajectory.json", road: "/demo/road.json", log: "/demo/log.json" };
const DIGITS: Record<string, number> = { s: 2, m: 1, "m/s": 1, "m/s²": 2 };
const fmt = (value: number, unit = "") => new Intl.NumberFormat("vi-VN", { maximumFractionDigits: DIGITS[unit] ?? 2 }).format(value);

export default function DemoCase({ onBack, onLogin }: { onBack: () => void; onLogin: () => void }) {
  const [data, setData] = useState<Case | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetch("/demo/case.json").then(r => { if (!r.ok) throw new Error(); return r.json(); })
      .then((d: Case) => { if (active) setData(d); })
      .catch(() => { if (active) setError("Không đọc được dữ liệu ca mẫu."); });
    return () => { active = false; };
  }, []);

  // SimReplay gọi /scenarios/{id}/trajectory|road|log; ca mẫu trả tệp tĩnh tương ứng.
  const request = useCallback(async (url: string) => {
    const name = url.split("/").pop() ?? "";
    const file = FILES[name];
    if (!file) throw new Error("Ca mẫu không có dữ liệu này.");
    const response = await fetch(file);
    if (!response.ok) throw new Error("Không đọc được dữ liệu ca mẫu.");
    return response.json();
  }, []);

  return <div className="demo-case">
    <header className="landing-bar">
      <div className="brand login-brand"><BrandMark /><div><b>ScenarioMiner</b></div></div>
      <nav className="landing-bar-actions" aria-label="Điều hướng ca mẫu">
        <ThemeToggle />
        <button type="button" className="secondary" onClick={onBack}>Về trang giới thiệu</button>
        <button type="button" className="primary" onClick={onLogin}>Đăng nhập</button>
      </nav>
    </header>
    <p className="demo-ribbon" role="note">Ca mẫu, chỉ đọc. Dữ liệu là một kịch bản thật đã xuất sẵn; không sửa, gửi duyệt hay tải được ở đây.</p>

    {error && <p className="error demo-body" role="alert">{error}</p>}
    {data && <main className="demo-body">
      <header className="demo-heading">
        <h1><TypeGlyph type={data.event_type} />Xe chen ngang (cut-in)</h1>
        <p>{data.code} · Scene {data.scene_id.slice(0, 8)} · sự kiện {fmt(data.start_time, "s")}–{fmt(data.end_time, "s")} s trong log</p>
      </header>

      <section className="demo-why" aria-labelledby="demo-why-title">
        <h2 id="demo-why-title">Vì sao chọn đoạn này</h2>
        <p>Detector luật (phiên bản {data.detector_version}) thấy một xe khác cắt vào đường đi phía trước xe ghi log. Xe đó bắt đầu cắt vào lúc {fmt(data.start_time, "s")} s và vào hẳn làn lúc {fmt(data.end_time, "s")} s trong log.</p>
        <p>Kịch bản lấy thêm 2 s trước sự kiện, nên t = 0 của kịch bản ứng với {fmt(data.clip_start, "s")} s trong log. Vùng tô trên thanh thời gian là đoạn sự kiện.</p>
      </section>

      <section className="demo-replay" aria-label="So sánh log gốc và kịch bản esmini">
        <SimReplay scenarioId="ca-mau" reloadKey="demo" request={request} isMock={false} withLog
          band={{ start: data.start_time - data.clip_start, end: data.end_time - data.clip_start, logOffset: data.clip_start }} />
      </section>

      <section className="demo-result" aria-labelledby="demo-result-title">
        <h2 id="demo-result-title">Kết quả chạy thử trên esmini</h2>
        <dl>
          <div><dt>Tệp XML</dt><dd>Hợp lệ</dd></div>
          <div><dt>esmini</dt><dd>Chạy hết, không va chạm</dd></div>
          <div><dt>Sai số dọc so với log</dt><dd>{fmt(data.rmse_longitudinal, "s")} m</dd></div>
          <div><dt>Sai số ngang so với log</dt><dd>{fmt(data.rmse_lateral, "s")} m</dd></div>
          <div><dt>Kiểm tra vật lý</dt><dd>{data.physics_status === "passed" ? "Không có cảnh báo" : data.physics_status}</dd></div>
          <div><dt>Ego</dt><dd>{data.ego_is_proxy ? "Xe minh họa" : "Xe ghi log"}</dd></div>
        </dl>
      </section>

      <section className="demo-params" aria-labelledby="demo-params-title">
        <h2 id="demo-params-title">Tham số kịch bản</h2>
        <p className="landing-muted">Giá trị log đo từ quỹ đạo thật và không sửa được. Khoảng Min–Max đề xuất bằng giá trị log × 0,8 và × 1,2, rồi cắt theo miền cho phép của từng tham số. Kỹ sư chỉnh khoảng này để sinh biến thể.</p>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Tham số</th><th>Giá trị log</th><th>Min</th><th>Max</th></tr></thead>
            <tbody>{data.parameters.map(p => <tr key={p.key}>
              <td>{p.label}</td>
              <td className="num">{fmt(p.observed, p.unit)} {p.unit}</td>
              <td className="num">{fmt(p.range_min, p.unit)} {p.unit}</td>
              <td className="num">{fmt(p.range_max, p.unit)} {p.unit}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </section>

      <section className="demo-next" aria-labelledby="demo-next-title">
        <h2 id="demo-next-title">Trong ứng dụng, bước tiếp theo là</h2>
        <ol>
          <li>Kỹ sư chỉnh khoảng Min–Max hoặc sinh biến thể, chạy thử lại trên esmini rồi gửi duyệt.</li>
          <li>Người duyệt xem lại quỹ đạo và video CARLA, rồi chấp nhận hoặc yêu cầu sửa kèm lời nhắn.</li>
          <li>Kịch bản đã chấp nhận vào thư viện và tải được gói .xosc + .xodr cho esmini và CARLA.</li>
        </ol>
        <button type="button" className="primary" onClick={onLogin}>Đăng nhập để làm việc</button>
      </section>
      <footer className="landing-footer">Dữ liệu: {data.dataset}, giấy phép {data.licence}.</footer>
    </main>}
  </div>;
}
