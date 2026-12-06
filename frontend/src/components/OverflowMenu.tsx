"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

// Menu phụ <details> dùng chung: tự đóng khi bấm ra ngoài, bấm Escape hoặc chọn mục bên trong
export function OverflowMenu({
  ariaLabel = "Thao tác khác",
  className = "relative shrink-0",
  summaryClassName = "list-none inline-flex h-11 w-11 items-center justify-center rounded-full text-lg font-bold text-on-surface-variant hover:bg-surface-container-low cursor-pointer [&::-webkit-details-marker]:hidden",
  children,
}: {
  ariaLabel?: string;
  className?: string;
  summaryClassName?: string;
  children: ReactNode;
}) {
  const detailsRef = useRef<HTMLDetailsElement>(null);
  const summaryRef = useRef<HTMLElement>(null);
  const [isOpen, setIsOpen] = useState(false);

  function closeMenu(returnFocus = false) {
    if (detailsRef.current) {
      detailsRef.current.open = false;
    }
    setIsOpen(false);
    if (returnFocus) {
      summaryRef.current?.focus();
    }
  }

  useEffect(() => {
    if (!isOpen) return;
    function handlePointerDown(event: PointerEvent) {
      if (detailsRef.current && !detailsRef.current.contains(event.target as Node)) {
        closeMenu();
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeMenu(true);
      }
    }
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  return (
    <details
      ref={detailsRef}
      className={className}
      onToggle={(event) => setIsOpen(event.currentTarget.open)}
    >
      <summary ref={summaryRef} aria-label={ariaLabel} className={summaryClassName}>
        ⋯
      </summary>
      <div
        onClick={(event) => {
          const target = event.target instanceof Element ? event.target : null;
          if (target?.closest("a, button")) {
            closeMenu();
          }
        }}
        className="absolute right-0 z-10 mt-1 w-48 rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-1 shadow-lg"
      >
        {children}
      </div>
    </details>
  );
}
