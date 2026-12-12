"use client";

import { useEffect } from "react";

export default function CursorSpotlight() {
  useEffect(() => {
    const enabled = window.matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
    let active: HTMLButtonElement | null = null;
    let frame = 0;
    let x = 0;
    let y = 0;

    function clear() {
      cancelAnimationFrame(frame);
      frame = 0;
      active?.removeAttribute("data-cursor-glow");
      active = null;
    }

    function move(event: PointerEvent) {
      if (!enabled.matches || event.pointerType !== "mouse") { clear(); return; }
      const button = event.target instanceof Element
        ? event.target.closest<HTMLButtonElement>(".app button:not(:disabled)") : null;
      if (button !== active) { clear(); active = button; }
      if (!active) return;
      x = event.clientX;
      y = event.clientY;
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        if (!active?.isConnected) { clear(); return; }
        const rect = active.getBoundingClientRect();
        active.style.setProperty("--cursor-x", `${x - rect.left}px`);
        active.style.setProperty("--cursor-y", `${y - rect.top}px`);
        active.setAttribute("data-cursor-glow", "");
      });
    }

    function leave(event: PointerEvent) {
      if (!active || (event.relatedTarget instanceof Node && active.contains(event.relatedTarget))) return;
      clear();
    }

    document.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerout", leave, { passive: true });
    document.addEventListener("pointercancel", clear);
    document.addEventListener("scroll", clear, true);
    window.addEventListener("blur", clear);
    enabled.addEventListener("change", clear);
    return () => {
      clear();
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerout", leave);
      document.removeEventListener("pointercancel", clear);
      document.removeEventListener("scroll", clear, true);
      window.removeEventListener("blur", clear);
      enabled.removeEventListener("change", clear);
    };
  }, []);
  return null;
}
