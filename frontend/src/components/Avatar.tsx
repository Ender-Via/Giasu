"use client";

/* eslint-disable @next/next/no-img-element -- URL ký có thời hạn từ kho riêng, không tối ưu qua Next được. */

import { useState } from "react";

const SIZE_CLASSES = {
  sm: "h-10 w-10 text-base",
  md: "h-14 w-14 text-xl",
  lg: "h-20 w-20 text-3xl",
} as const;

// Ảnh đại diện; chưa có ảnh hoặc ảnh không tải được thì hiện chữ cái đầu của họ tên.
// Tên luôn hiện cạnh ảnh nên ảnh chỉ mang tính trang trí với trình đọc màn hình.
export function Avatar({
  name,
  url,
  size = "sm",
}: {
  name: string;
  url: string | null | undefined;
  size?: keyof typeof SIZE_CLASSES;
}) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const showImage = Boolean(url) && url !== failedUrl;

  return (
    <span
      aria-hidden="true"
      className={`inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-full bg-primary-fixed font-bold text-primary ${SIZE_CLASSES[size]}`}
    >
      {showImage ? (
        <img
          src={url ?? undefined}
          alt=""
          onError={() => setFailedUrl(url ?? null)}
          className="h-full w-full object-cover"
        />
      ) : (
        name.trim().charAt(0).toUpperCase() || "?"
      )}
    </span>
  );
}
