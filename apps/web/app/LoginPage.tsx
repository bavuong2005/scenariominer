"use client";

import { useState } from "react";
import HeroReplay from "./HeroReplay";
import ThemeToggle from "./ThemeToggle";
import { BrandMark } from "./TypeGlyph";

type Role = "admin" | "engineer" | "reviewer";
type AuthUser = { id: string; username: string; name: string; role: Role };

const API = process.env.NEXT_PUBLIC_API_URL || "/api/v1";

const steps = [
  { title: "Nạp log", body: "Chọn tập log Argoverse 2. Hệ thống chuẩn hóa quỹ đạo của mọi xe và người đi bộ." },
  { title: "Phát hiện tình huống", body: "Detector luật tìm cut-in, phanh gấp, người đi bộ băng ngang, xe lấn làn và xe tách làn." },
  { title: "Sinh và chạy thử", body: "Mỗi sự kiện thành một kịch bản .xosc trên bản đồ của log, chạy thử một lần trên esmini." },
  { title: "Duyệt rồi vào thư viện", body: "Người duyệt xem lại, chấp nhận hoặc yêu cầu sửa. Chỉ bản đã chấp nhận mới tải chính thức." },
];

const terms = [
  ["Ego", "Xe được xem là xe đang kiểm thử. Thường là xe ghi log; khi log không có xe phù hợp thì dùng xe minh họa và gắn nhãn rõ."],
  ["TTC", "Thời gian tới va chạm nếu hai xe giữ nguyên tốc độ. Dưới 1,5 s là nghiêm trọng, dưới 3 s là nhẹ (FHWA SSAM)."],
  ["OpenSCENARIO (.xosc)", "Tệp mô tả ai làm gì, lúc nào. Simulator đọc tệp này để dựng lại tình huống."],
  ["OpenDRIVE (.xodr)", "Tệp mô tả mặt đường và làn xe mà kịch bản chạy trên đó."],
  ["esmini", "Simulator nhẹ, chạy không cần màn hình. Dùng để kiểm tra kịch bản chạy hết và đo sai số so với log."],
  ["CARLA", "Simulator 3D. Người duyệt có thể yêu cầu quay video ba góc để xem kịch bản trực quan hơn."],
];

const roles = [
  ["Kỹ sư kịch bản", "Chạy pipeline, chỉnh khoảng Min/Max của tham số, sinh biến thể và gửi duyệt."],
  ["Người duyệt", "Xem quỹ đạo, video và cảnh báo vật lý, rồi chấp nhận, từ chối hoặc yêu cầu sửa kèm lời nhắn."],
  ["Quản trị", "Thấy cả năm tab, xem báo cáo từng lần chạy."],
];

export default function LoginPage({ onLogin, onDemo }: { onLogin: (user: AuthUser) => void; onDemo: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      const response = await fetch(`${API}/auth/login`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.user) {
        const detail = data.detail;
        throw new Error(detail?.message || (typeof detail === "string" ? detail : "Tên đăng nhập hoặc mật khẩu không đúng."));
      }
      onLogin(data.user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="landing">
      <header className="landing-bar">
        <div className="brand login-brand"><BrandMark /><div><b>ScenarioMiner</b></div></div>
        <nav className="landing-bar-actions" aria-label="Lối vào">
          <ThemeToggle />
          <button type="button" className="secondary" onClick={onDemo}>Xem ca mẫu</button>
          <a className="primary landing-login-link" href="#dang-nhap">Đăng nhập</a>
        </nav>
      </header>

      <main>
        <section className="landing-hero" aria-labelledby="landing-title">
          <div className="landing-hero-copy">
            <h1 id="landing-title">Từ log lái xe tới kịch bản mô phỏng đã duyệt</h1>
            <p className="landing-lead">ScenarioMiner đọc log lái xe công khai, tìm các tình huống đáng kiểm thử và xuất thành kịch bản OpenSCENARIO chạy được trên esmini và CARLA. Kịch bản chỉ vào thư viện sau khi có người duyệt.</p>
            <div className="landing-cta">
              <button type="button" className="primary" onClick={onDemo}>Xem ca mẫu</button>
              <a className="secondary landing-login-link" href="#dang-nhap">Đăng nhập</a>
            </div>
            <p className="landing-fact">Ca mẫu: một xe chen vào trước xe ghi log ở 5,3–8,3 s. Kịch bản esmini lệch log 0,06 m theo chiều dọc và 0,09 m theo chiều ngang.</p>
          </div>
          <HeroReplay eventStart={5.3} eventEnd={8.3} />
        </section>

        <section className="landing-section" aria-labelledby="landing-flow">
          <h2 id="landing-flow">Một lần bấm, bốn bước</h2>
          <ol className="landing-steps">
            {steps.map(step => <li key={step.title}><b>{step.title}</b><span>{step.body}</span></li>)}
          </ol>
        </section>

        <section className="landing-section landing-split" aria-labelledby="landing-terms">
          <div>
            <h2 id="landing-terms">Thuật ngữ trên màn hình</h2>
            <p className="landing-muted">Các từ này xuất hiện ở tab Kịch bản và Hàng duyệt.</p>
          </div>
          <dl className="landing-terms">
            {terms.map(([term, text]) => <div key={term}><dt>{term}</dt><dd>{text}</dd></div>)}
          </dl>
        </section>

        <section className="landing-section landing-split landing-access" aria-labelledby="landing-roles">
          <div>
            <h2 id="landing-roles">Ai làm gì</h2>
            <dl className="landing-roles">
              {roles.map(([role, text]) => <div key={role}><dt>{role}</dt><dd>{text}</dd></div>)}
            </dl>
          </div>
          <form className="card login-card" id="dang-nhap" onSubmit={event => void submit(event)}>
            <h2>Đăng nhập</h2>
            <p className="login-card-note">Dùng tài khoản nhóm cấp. Chưa có tài khoản thì xem ca mẫu, không cần đăng nhập.</p>
            <label>Tên đăng nhập
              <input name="username" autoComplete="username" value={username} onChange={event => setUsername(event.target.value)} required />
            </label>
            <label htmlFor="login-password">Mật khẩu</label>
            <div className="password-field">
              <input id="login-password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} required />
              <button type="button" className="password-toggle" aria-pressed={showPassword}
                aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"} title={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                onClick={() => setShowPassword(value => !value)}>
                <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
                  <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" />
                  <circle cx="12" cy="12" r="3" />
                  {showPassword && <path d="M4 20 20 4" />}
                </svg>
              </button>
            </div>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button className="primary" type="submit" disabled={pending}>{pending ? "Đang đăng nhập…" : "Đăng nhập"}</button>
          </form>
        </section>
      </main>

      <footer className="landing-footer">Dữ liệu ca mẫu: Argoverse 2 Motion Forecasting, giấy phép CC BY-NC-SA 4.0. Mọi kịch bản chỉ chạy trong mô phỏng.</footer>
    </div>
  );
}
