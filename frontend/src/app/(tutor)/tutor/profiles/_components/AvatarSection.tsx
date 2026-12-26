"use client";

import { useRef, useState, type ChangeEvent } from "react";
import { ApiErrorAlert, Avatar, Button, ErrorAlert, Icons } from "@/components";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import { AVATAR_INPUT_ACCEPT, validateAvatarFile } from "@/lib/files";
import { useMyAvatar, useReplaceAvatar } from "../_lib/tutor-avatar-api";

// Ảnh đại diện của gia sư, dùng chung cho mọi hồ sơ
export function AvatarSection({
  onStart,
  onSuccess,
}: {
  onStart: () => void;
  onSuccess: (message: string) => void;
}) {
  const { user } = useAuth();
  const { data, isPending, isError, error, refetch } = useMyAvatar();
  const replaceAvatar = useReplaceAvatar();
  const inputRef = useRef<HTMLInputElement>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  async function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    // Xóa giá trị để chọn lại đúng tệp cũ vẫn kích hoạt onChange
    event.target.value = "";
    if (!file) return;
    onStart();
    replaceAvatar.reset();
    const invalid = await validateAvatarFile(file);
    setFileError(invalid);
    if (!invalid) {
      replaceAvatar.mutate(file, { onSuccess: () => onSuccess("Đã cập nhật ảnh đại diện.") });
    }
  }

  return (
    <section
      aria-labelledby="avatar-heading"
      className="space-y-3 rounded-2xl border border-slate-200/90 bg-surface-container-lowest p-4 shadow-sm sm:p-5"
    >
      <div className="flex flex-wrap items-center gap-4">
        <Avatar name={user?.fullName ?? ""} url={data?.avatarUrl} size="lg" />
        <div className="min-w-0 flex-1 space-y-1">
          <h2 id="avatar-heading" className="font-semibold text-on-surface">
            Ảnh đại diện
          </h2>
          <p className="text-sm text-on-surface-variant">
            Phụ huynh thấy ảnh này khi xem hồ sơ và nhắn tin với bạn. JPG hoặc PNG, tối đa 2 MB.
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept={AVATAR_INPUT_ACCEPT}
          onChange={handleChange}
          className="hidden"
          aria-label="Chọn ảnh đại diện"
        />
        <Button
          variant="outline"
          className="min-h-11 sm:min-h-0"
          icon={<Icons.Camera />}
          disabled={isPending}
          isLoading={replaceAvatar.isPending}
          onClick={() => inputRef.current?.click()}
        >
          {data?.avatarUrl ? "Đổi ảnh" : "Tải ảnh lên"}
        </Button>
      </div>
      {isError ? (
        <ErrorAlert
          title="Không tải được ảnh đại diện"
          message={toApiError(error).message}
          onRetry={() => void refetch()}
        />
      ) : null}
      {fileError ? (
        <p role="alert" className="text-sm font-medium text-error">
          {fileError}
        </p>
      ) : null}
      {replaceAvatar.isError ? <ApiErrorAlert error={replaceAvatar.error} /> : null}
    </section>
  );
}
