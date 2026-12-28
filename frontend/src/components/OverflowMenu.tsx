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
  const menuRef = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [openUpward, setOpenUpward] = useState(false);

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
      onToggle={(event) => {
        const nextOpen = event.currentTarget.open;
        setIsOpen(nextOpen);
        if (nextOpen) {
          const summaryRect = summaryRef.current?.getBoundingClientRect();
          const menuHeight = menuRef.current?.offsetHeight || 96;
          if (summaryRect) {
            const spaceBelow = window.innerHeight - summaryRect.bottom;
            setOpenUpward(spaceBelow < menuHeight + 12 && summaryRect.top > spaceBelow);
          }
        } else {
          setOpenUpward(false);
        }
      }}
    >
      <summary ref={summaryRef} aria-label={ariaLabel} className={summaryClassName}>
        ⋯
      </summary>
      <div
        ref={menuRef}
        onClick={(event) => {
          const target = event.target instanceof Element ? event.target : null;
          if (target?.closest("a, button")) {
            closeMenu();
          }
        }}
        className={`absolute right-0 z-20 w-48 rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-1 shadow-lg ${openUpward ? "bottom-full mb-1" : "top-full mt-1"}`}
      >
        {children}
      </div>
    </details>
  );
}
