/** Biểu tượng nét cho năm loại tình huống và dấu thương hiệu. Màu theo currentColor. */

const paths: Record<string, React.ReactNode> = {
  // Xe chuyển từ làn bên trái vào làn của mình.
  cut_in: <>
    <path d="M4 3v18M20 3v18" />
    <path d="M12 4v3M12 11v3M12 18v2" opacity=".45" />
    <path d="M7.5 20c0-5 9-6 9-12" />
    <path d="m13.6 9.6 2.9-2.4 1.6 3.4" />
  </>,
  // Xe nhìn từ trên xuống, vạch dừng phía trước.
  hard_braking: <>
    <rect x="8" y="9" width="8" height="12" rx="2" />
    <path d="M9.5 12.5h5" />
    <path d="M5 5.5h14" />
    <path d="M8 3h8" opacity=".45" />
  </>,
  // Người đi qua vạch kẻ đường.
  pedestrian_crossing: <>
    <circle cx="12" cy="4.6" r="1.7" />
    <path d="m9.6 15.5 2-5 2.6 2 1.8 2.5M11.6 10.5l-2.6 1.6-.8 2.4M12.2 12.4l-.9 3.6-2.2 2.6" />
    <path d="M3 21h3.5M10.2 21h3.6M17.5 21H21" />
  </>,
  // Xe từ làn ngược chiều lấn qua vạch giữa, mũi tên đi xuống.
  oncoming_intrusion: <>
    <path d="M4 3v18M20 3v18" />
    <path d="M12 3v3M12 9v3M12 15v3" opacity=".45" />
    <path d="M7.5 4c0 6 7 7 7 13" />
    <path d="m11.8 15.6 2.7 2.4 1.6-3.3" />
  </>,
  // Xe trước rời làn của mình, để lộ xe đứng yên phía trước.
  cut_out: <>
    <path d="M4 3v18M20 3v18" />
    <path d="M12 4v3M12 11v3M12 18v2" opacity=".45" />
    <rect x="5.8" y="3" width="3.6" height="4.4" rx="1" />
    <path d="M7.5 20c0-5 9-6 9-11" />
    <path d="m13.8 10.6 2.7-2.4 1.6 3.4" />
  </>,
};

export function TypeGlyph({ type, className }: { type: string; className?: string }) {
  const glyph = paths[type];
  if (!glyph) return null;
  return <svg className={`type-glyph ${className ?? ""}`} viewBox="0 0 24 24" aria-hidden="true" focusable="false">{glyph}</svg>;
}

/** Dấu ScenarioMiner: chữ S vẽ thành một đoạn đường có vạch giữa; chấm hổ phách là sự kiện được khai thác từ log. */
export function BrandMark() {
  return <span className="brand-mark" aria-hidden="true">
    <svg viewBox="0 0 32 32" focusable="false">
      <path className="brand-road" d="M23 8.5h-9.5a4.25 4.25 0 0 0 0 8.5h5a4.25 4.25 0 0 1 0 8.5H9" />
      <path className="brand-lane" d="M23 8.5h-9.5a4.25 4.25 0 0 0 0 8.5h5a4.25 4.25 0 0 1 0 8.5H9" />
      <circle className="brand-event" cx="23.4" cy="8.5" r="2.6" />
    </svg>
  </span>;
}
