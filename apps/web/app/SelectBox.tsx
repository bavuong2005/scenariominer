"use client";

import { useEffect, useId, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";

export type SelectOption = {
  value: string;
  label: string;
  description?: string;
};

type SelectBoxProps = {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  ariaLabel: string;
  className?: string;
  disabled?: boolean;
  placeholder?: string;
};

export default function SelectBox({
  value,
  options,
  onChange,
  ariaLabel,
  className = "",
  disabled = false,
  placeholder = "Chọn một mục",
}: SelectBoxProps) {
  const id = useId();
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const optionRefs = useRef<Array<HTMLDivElement | null>>([]);
  const typeahead = useRef("");
  const typeaheadLastAt = useRef(0);
  const typeaheadTimer = useRef<number | null>(null);
  const selectedIndex = options.findIndex(option => option.value === value);
  const [open, setOpen] = useState(false);
  const [menuStyle, setMenuStyle] = useState<CSSProperties | null>(null);
  const [opensAbove, setOpensAbove] = useState(false);
  const [activeIndex, setActiveIndex] = useState(Math.max(selectedIndex, 0));
  const selected = selectedIndex >= 0 ? options[selectedIndex] : null;
  const listboxId = `${id}-listbox`;

  useEffect(() => {
    if (!open) return;
    function closeOutside(event: PointerEvent) {
      const target = event.target as Node;
      if (!root.current?.contains(target) && !menu.current?.contains(target)) setOpen(false);
    }
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [open]);

  useLayoutEffect(() => {
    if (!open || !trigger.current) return;
    function positionMenu() {
      const rect = trigger.current?.getBoundingClientRect();
      if (!rect) return;
      const compact = root.current?.classList.contains("selectbox--compact") ?? false;
      const viewportPadding = 10;
      const width = Math.min(Math.max(rect.width, compact ? 210 : 240), window.innerWidth - viewportPadding * 2);
      const alignedLeft = compact ? rect.right - width : rect.left;
      const left = Math.max(viewportPadding, Math.min(alignedLeft, window.innerWidth - width - viewportPadding));
      const estimatedHeight = Math.min(320, Math.max(112, options.length * 52 + 12));
      const below = window.innerHeight - rect.bottom - 8;
      const above = rect.top - 8;
      const openUp = below < estimatedHeight && above > below;
      const available = Math.max(112, Math.min(320, (openUp ? above : below) - 4));
      const top = openUp ? Math.max(8, rect.top - available - 6) : Math.min(window.innerHeight - available - 8, rect.bottom + 6);
      setOpensAbove(openUp);
      setMenuStyle({ position: "fixed", top, right: "auto", bottom: "auto", left, width, maxHeight: available });
    }
    positionMenu();
    window.addEventListener("resize", positionMenu);
    window.addEventListener("scroll", positionMenu, true);
    return () => {
      window.removeEventListener("resize", positionMenu);
      window.removeEventListener("scroll", positionMenu, true);
    };
  }, [open, options.length]);

  useEffect(() => {
    if (open && options.length) {
      optionRefs.current[activeIndex]?.scrollIntoView({ block: "nearest" });
    }
  }, [activeIndex, open, options.length]);

  useEffect(() => () => {
    if (typeaheadTimer.current !== null) window.clearTimeout(typeaheadTimer.current);
  }, []);

  function showMenu(index = selectedIndex >= 0 ? selectedIndex : 0) {
    setActiveIndex(Math.max(0, Math.min(index, options.length - 1)));
    setOpen(true);
  }

  function choose(index: number) {
    const option = options[index];
    if (!option) return;
    onChange(option.value);
    setOpen(false);
    window.requestAnimationFrame(() => trigger.current?.focus());
  }

  function moveActive(delta: number) {
    if (!options.length) return;
    setActiveIndex(index => (index + delta + options.length) % options.length);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "Tab") {
      setOpen(false);
      return;
    }

    if (event.key === "Escape") {
      if (open) {
        event.preventDefault();
        setOpen(false);
      }
      return;
    }

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) showMenu(selectedIndex >= 0 ? selectedIndex : event.key === "ArrowDown" ? 0 : options.length - 1);
      else moveActive(event.key === "ArrowDown" ? 1 : -1);
      return;
    }

    if (event.key === "Home" || event.key === "End") {
      if (!options.length) return;
      event.preventDefault();
      setOpen(true);
      setActiveIndex(event.key === "Home" ? 0 : options.length - 1);
      return;
    }

    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (open) choose(activeIndex);
      else showMenu();
      return;
    }

    if (event.key.length === 1 && !event.ctrlKey && !event.altKey && !event.metaKey && options.length) {
      const now = Date.now();
      typeahead.current = now - typeaheadLastAt.current > 700
        ? event.key.toLocaleLowerCase()
        : typeahead.current + event.key.toLocaleLowerCase();
      typeaheadLastAt.current = now;
      if (typeaheadTimer.current !== null) window.clearTimeout(typeaheadTimer.current);
      typeaheadTimer.current = window.setTimeout(() => { typeahead.current = ""; }, 700);

      const start = open ? (activeIndex + 1) % options.length : (selectedIndex + 1) % options.length;
      const match = Array.from({ length: options.length }, (_, offset) => (start + offset) % options.length)
        .find(index => options[index].label.toLocaleLowerCase().startsWith(typeahead.current));
      if (match !== undefined) {
        event.preventDefault();
        setActiveIndex(match);
        setOpen(true);
      }
    }
  }

  return <div className={`selectbox ${className}`.trim()} ref={root}>
    <button
      ref={trigger}
      type="button"
      className="selectbox-trigger"
      role="combobox"
      aria-label={ariaLabel}
      aria-haspopup="listbox"
      aria-expanded={open}
      aria-controls={open ? listboxId : undefined}
      aria-activedescendant={open && options.length ? `${id}-option-${activeIndex}` : undefined}
      disabled={disabled}
      onClick={() => open ? setOpen(false) : showMenu()}
      onKeyDown={handleKeyDown}
    >
      <span className="selectbox-copy">
        {selected ? <>
          <span className="selectbox-value">{selected.label}</span>
          {selected.description && <span className="selectbox-description">{selected.description}</span>}
        </> : <span className="selectbox-value is-placeholder">{placeholder}</span>}
      </span>
      <span className="selectbox-chevron" aria-hidden="true">
        <svg viewBox="0 0 20 20" focusable="false"><path d="m5.5 7.5 4.5 4 4.5-4" /></svg>
      </span>
    </button>
    {open && typeof document !== "undefined" && createPortal(<div ref={menu} className={`selectbox-menu ${opensAbove ? "selectbox-menu--above" : ""}`} style={menuStyle ?? undefined} id={listboxId} role="listbox" aria-label={`Lựa chọn · ${ariaLabel}`}>
      {options.length ? options.map((option, index) => {
        const isSelected = option.value === value;
        const isActive = index === activeIndex;
        return <div
          key={option.value}
          ref={element => { optionRefs.current[index] = element; }}
          id={`${id}-option-${index}`}
          className={`selectbox-option ${isActive ? "is-active" : ""} ${isSelected ? "is-selected" : ""}`.trim()}
          role="option"
          aria-selected={isSelected}
          onPointerEnter={() => setActiveIndex(index)}
          onClick={event => {
            // A surrounding label would otherwise activate the trigger again.
            event.preventDefault();
            event.stopPropagation();
            choose(index);
          }}
        >
          <span className="selectbox-option-copy">
            <span className="selectbox-option-label">{option.label}</span>
            {option.description && <span className="selectbox-option-description">{option.description}</span>}
          </span>
          <span className="selectbox-check" aria-hidden="true">
            {isSelected && <svg viewBox="0 0 20 20" focusable="false"><path d="m4.5 10.5 3.5 3.5 7.5-8" /></svg>}
          </span>
        </div>;
      }) : <div className="selectbox-empty" role="status">Chưa có lựa chọn</div>}
    </div>, document.body)}
  </div>;
}
