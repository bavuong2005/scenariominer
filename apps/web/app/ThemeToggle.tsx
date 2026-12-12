"use client";

import { useEffect, useState } from "react";

type Theme = "light" | "dark";
const STORAGE_KEY = "scenariominer-theme";

export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    // Có thể có hai nút (thanh trên và menu điện thoại): theo dõi data-theme để nút nào cũng đúng.
    const read = () => setTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
    read();
    const observer = new MutationObserver(read);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  function toggleTheme() {
    const nextTheme: Theme = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = nextTheme;
    setTheme(nextTheme);

    try {
      window.localStorage.setItem(STORAGE_KEY, nextTheme);
    } catch {
      // The current page still changes theme if browser storage is unavailable.
    }
  }

  return (
    <button
      type="button"
      className="theme-toggle"
      role="switch"
      aria-label="Chế độ tối"
      aria-checked={theme === "dark"}
      title={"Chuyển sang giao diện " + (theme === "dark" ? "sáng" : "tối")}
      onClick={toggleTheme}
    >
      <span className="theme-toggle-track" aria-hidden="true">
        <span className="theme-toggle-thumb">
          {theme === "dark" ? (
            <svg viewBox="0 0 20 20" focusable="false">
              <path d="M16.1 12.7A6.7 6.7 0 0 1 7.3 3.9a6.8 6.8 0 1 0 8.8 8.8Z" />
            </svg>
          ) : (
            <svg viewBox="0 0 20 20" focusable="false">
              <circle cx="10" cy="10" r="3.2" />
              <path d="M10 1.8v2M10 16.2v2M18.2 10h-2M3.8 10h-2m14-5.8-1.4 1.4M5.6 14.4l-1.4 1.4m11.6 0-1.4-1.4M5.6 5.6 4.2 4.2" />
            </svg>
          )}
        </span>
      </span>
      <span className="theme-toggle-label">{theme === "dark" ? "Tối" : "Sáng"}</span>
    </button>
  );
}
