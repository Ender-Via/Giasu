"use client";

import React, { useEffect, useEffectEvent, useId } from "react";
import { Icons } from "./Icons";

export type ModalSize = "sm" | "md" | "lg" | "xl";

export interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: React.ReactNode;
  description?: React.ReactNode;
  children: React.ReactNode;
  size?: ModalSize;
  closeOnBackdropClick?: boolean;
  closeOnEscape?: boolean;
  showCloseButton?: boolean;
  ariaLabelledBy?: string;
  className?: string;
}

const SIZE_CLASSES: Record<ModalSize, string> = {
  sm: "max-w-sm",
  md: "max-w-md",
  lg: "max-w-lg",
  xl: "max-w-2xl",
};

// Các hộp thoại dùng chung một bộ xử lý Escape và giữ khóa cuộn đến khi đóng hết.
const openModals: Array<() => void> = [];
let originalOverflow = "";

function handleKeyDown(event: KeyboardEvent) {
  if (event.key !== "Escape" || event.defaultPrevented || event.repeat) return;
  openModals.at(-1)?.();
}

export function Modal({
  isOpen,
  onClose,
  title,
  description,
  children,
  size = "md",
  closeOnBackdropClick = true,
  closeOnEscape = true,
  showCloseButton = true,
  ariaLabelledBy,
  className = "",
}: ModalProps) {
  const titleId = useId();
  const onEscape = useEffectEvent(() => {
    if (closeOnEscape) onClose();
  });

  useEffect(() => {
    if (!isOpen) return;

    if (openModals.length === 0) {
      originalOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    }
    const close = () => onEscape();
    openModals.push(close);

    return () => {
      openModals.splice(openModals.indexOf(close), 1);
      if (openModals.length === 0) {
        document.body.style.overflow = originalOverflow;
        window.removeEventListener("keydown", handleKeyDown);
      }
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const effectiveTitleId = ariaLabelledBy || (title ? titleId : undefined);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby={effectiveTitleId}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
    >
      {/* Lớp nền mờ (Backdrop) */}
      <div
        className="fixed inset-0 bg-on-surface/40 backdrop-blur-sm transition-opacity"
        onClick={closeOnBackdropClick ? onClose : undefined}
      />

      {/* Khung nội dung hộp thoại */}
      <div
        className={`relative z-10 flex max-h-[calc(100dvh-2rem)] sm:max-h-[calc(100dvh-3rem)] w-full flex-col rounded-3xl bg-surface-container-lowest p-6 shadow-2xl transition-all duration-200 text-left ${SIZE_CLASSES[size]} ${className}`}
      >
        {/* Tiêu đề & nút đóng */}
        {(title || showCloseButton) && (
          <div className="flex shrink-0 items-start justify-between gap-4 mb-4">
            <div className="space-y-1">
              {title && (
                <h3
                  id={titleId}
                  className="text-lg font-bold text-on-surface leading-snug"
                >
                  {title}
                </h3>
              )}
              {description && (
                <p className="text-xs text-on-surface-variant leading-relaxed">
                  {description}
                </p>
              )}
            </div>

            {showCloseButton && (
              <button
                type="button"
                onClick={onClose}
                aria-label="Đóng hộp thoại"
                className="shrink-0 p-1.5 rounded-full text-outline hover:bg-surface-container-low hover:text-on-surface transition-colors cursor-pointer"
              >
                <Icons.Close />
              </button>
            )}
          </div>
        )}

        {/* Nội dung chính */}
        <div className="min-h-0 flex-1 overflow-y-auto text-sm text-on-surface">{children}</div>
      </div>
    </div>
  );
}
