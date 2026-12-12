"use client";

import { useId, useState } from "react";

export default function InfoTip({ text, label = "Thông tin thêm về màn hình", attention = false }: { text: string; label?: string; attention?: boolean }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  return <span className={`info-tip ${attention ? "info-tip-attention" : ""} ${open ? "is-open" : ""}`} onBlur={() => setOpen(false)}
    onKeyDown={event => { if (event.key === "Escape") setOpen(false); }}>
    <button type="button" className="info-tip-trigger" aria-label={label}
      aria-describedby={id} aria-expanded={open} onClick={() => setOpen(value => !value)}>
      <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><circle cx="10" cy="10" r="7.5" fill="none" stroke="currentColor" strokeWidth="1.5"/><path d="M10 9v5" stroke="currentColor" strokeWidth="1.6"/><circle cx="10" cy="6" r="1" fill="currentColor"/></svg>
    </button>
    <span className="info-tip-content" id={id} role="tooltip">{text}</span>
  </span>;
}
