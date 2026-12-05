"use client";

import Link from "next/link";
import { Icons } from "@/components";

// SCR-TUT-04 [3] & SCR-TUT-05 [4]: dải nhắc khi chưa có hồ sơ mặc định đã duyệt (FR-08)
export function ScoringProfileReminder() {
  return (
    <div className="rounded-2xl border border-primary/20 bg-surface-container-low p-4 flex flex-wrap items-center justify-between gap-3 text-sm">
      <div className="flex items-start gap-2.5 text-on-surface">
        <span className="text-primary shrink-0 mt-0.5" aria-hidden="true">
          <Icons.Info />
        </span>
        <p>Hoàn thiện và gửi duyệt hồ sơ mặc định để xem điểm phù hợp.</p>
      </div>
      <Link
        href="/tutor/profiles"
        className="inline-flex min-h-11 sm:min-h-0 items-center font-semibold text-primary hover:underline shrink-0"
      >
        Hồ sơ gia sư →
      </Link>
    </div>
  );
}
