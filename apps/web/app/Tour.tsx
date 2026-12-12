"use client";

import { useEffect, useLayoutEffect, useState } from "react";

/** R64: tour ngắn theo vai trò, lần đầu đăng nhập trên trình duyệt này. Chỉ là UI, không đổi quyền. */
type Role = "admin" | "engineer" | "reviewer";
type Step = { tab: string; title: string; body: string };

const STEPS: Record<string, Step> = {
  "Nạp log": { tab: "Nạp log", title: "Nạp log", body: "Chọn tập log, số scene và loại tình huống rồi bấm chạy. Tiến độ năm bước hiện ngay bên dưới; xong thì kịch bản nháp có ở tab Kịch bản." },
  "Kịch bản": { tab: "Kịch bản", title: "Kịch bản", body: "Mỗi sự kiện là một kịch bản nháp. So log gốc với esmini, chỉnh khoảng Min–Max, chạy thử lại rồi gửi duyệt. Chế độ Biến thể chứa các kịch bản sinh thêm." },
  "Hàng duyệt": { tab: "Hàng duyệt", title: "Hàng duyệt", body: "Kịch bản đang chờ quyết định. Xem bằng 2D, esmini hoặc video CARLA; từ chối hay yêu cầu sửa phải kèm lời nhắn." },
  "Thư viện": { tab: "Thư viện", title: "Thư viện", body: "Tra cứu theo loại và trạng thái. Bản đã duyệt và chạy hết trên esmini mới tải chính thức; bản nháp tải ở tab Kịch bản." },
  "Báo cáo": { tab: "Báo cáo", title: "Báo cáo", body: "Số scene, số sự kiện, tỉ lệ chạy hết trên esmini và sai số tái hiện của từng lần chạy." },
};
const ORDER: Record<Role, string[]> = {
  engineer: ["Nạp log", "Kịch bản", "Hàng duyệt", "Thư viện"],
  reviewer: ["Hàng duyệt", "Thư viện"],
  admin: ["Nạp log", "Kịch bản", "Hàng duyệt", "Thư viện", "Báo cáo"],
};

export const tourKey = (role: Role) => `scenariominer-tour-done-${role}`;

export default function Tour({ role, onTab, onClose }: { role: Role; onTab: (tab: string) => void; onClose: () => void }) {
  const steps = ORDER[role].map(label => STEPS[label]);
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [vertical, setVertical] = useState(true);
  const step = steps[index];

  useEffect(() => { onTab(step.tab); }, [step.tab, onTab]);

  useLayoutEffect(() => {
    // Đo lại khi cửa sổ hay chính mục menu đổi kích thước (menu chuyển giữa thanh dọc và thanh ngang).
    const target = document.querySelector<HTMLElement>(`[data-tour="${step.tab}"]`);
    let frame = 0;
    const measure = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        setRect(target && target.offsetParent ? target.getBoundingClientRect() : null);
        const bar = target?.closest(".sidebar")?.getBoundingClientRect();
        setVertical(!!bar && bar.height > bar.width * 1.5);
      });
    };
    measure();
    const observer = new ResizeObserver(measure);
    if (target) observer.observe(target);
    observer.observe(document.body);
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [step.tab]);

  function finish() {
    try { window.localStorage.setItem(tourKey(role), "1"); } catch { /* bộ nhớ trình duyệt bị chặn: tour hiện lại lần sau */ }
    onClose();
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") finish(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  // Thẻ đặt cạnh mục menu; màn hẹp (menu thu gọn hoặc ẩn) thì đặt giữa đáy màn hình.
  const anchored = rect && vertical && rect.right + 360 <= window.innerWidth;
  const style = anchored ? { top: Math.max(12, Math.min(rect.top - 8, window.innerHeight - 240)), left: rect.right + 14 } : undefined;
  const last = index === steps.length - 1;

  return <div className="tour-layer" role="dialog" aria-modal="false" aria-labelledby="tour-title">
    {anchored && <span className="tour-spot" aria-hidden="true" style={{ top: rect.top - 4, left: rect.left - 4, width: rect.width + 8, height: rect.height + 8 }} />}
    <div className={`tour-card${anchored ? " is-anchored" : ""}`} style={style}>
      <span className="tour-count">Bước {index + 1}/{steps.length}</span>
      <h2 id="tour-title">{step.title}</h2>
      <p>{step.body}</p>
      {last && <p className="tour-hint">Nút <b>?</b> trên thanh trên cùng (điện thoại: trong Menu) mở lại hướng dẫn này.</p>}
      <div className="tour-actions">
        <button type="button" className="secondary" onClick={finish}>Bỏ qua</button>
        {index > 0 && <button type="button" className="secondary" onClick={() => setIndex(index - 1)}>Quay lại</button>}
        <button type="button" className="primary" autoFocus onClick={() => last ? finish() : setIndex(index + 1)}>{last ? "Xong" : "Tiếp"}</button>
      </div>
    </div>
  </div>;
}
