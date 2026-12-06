"use client";

import { useId } from "react";
import { FILE_INPUT_ACCEPT, formatFileSize, validateFileTypesAndSizes } from "@/lib/files";
import { MAX_VIOLATION_EVIDENCES } from "@/lib/violation-reports-api";
import { Button } from "../Button";

// Chọn nhiều tệp minh chứng cho báo cáo vi phạm (SCR-COM-04 [4], [7]): kiểm loại, dung lượng và
// số tệp còn được thêm trước khi nhận (ui-screens.md §4.5); danh sách tệp đã chọn có nút Bỏ.
export function EvidenceFilePicker({
  label,
  files,
  maxFiles,
  error,
  disabled = false,
  onChange,
  onError,
}: {
  label: string;
  files: File[];
  maxFiles: number;
  error?: string | null;
  disabled?: boolean;
  onChange: (files: File[]) => void;
  onError: (message: string | null) => void;
}) {
  const inputId = useId();

  function handleSelect(event: React.ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files ?? []);
    // Xóa giá trị để chọn lại cùng một tệp vẫn kích hoạt onChange
    event.target.value = "";
    if (selected.length === 0) return;
    const next = [...files, ...selected];
    if (next.length > maxFiles) {
      onError(
        maxFiles <= 0
          ? `Báo cáo đã đủ ${MAX_VIOLATION_EVIDENCES} tệp minh chứng.`
          : maxFiles < MAX_VIOLATION_EVIDENCES
            ? `Chỉ thêm được tối đa ${maxFiles} tệp nữa`
            : `Tối đa ${MAX_VIOLATION_EVIDENCES} tệp minh chứng`
      );
      return;
    }
    const errors = validateFileTypesAndSizes(selected);
    if (errors.length > 0) {
      onError(errors.join("\n"));
      return;
    }
    onError(null);
    onChange(next);
  }

  function removeAt(index: number) {
    onError(null);
    onChange(files.filter((_, current) => current !== index));
  }

  return (
    <div className="space-y-1.5">
      <p id={`${inputId}-label`} className="block text-sm font-semibold text-on-surface">
        {label}
      </p>
      <input
        id={inputId}
        type="file"
        multiple
        accept={FILE_INPUT_ACCEPT}
        disabled={disabled || files.length >= maxFiles}
        aria-labelledby={`${inputId}-label`}
        aria-describedby={`${inputId}-help`}
        aria-invalid={error ? "true" : "false"}
        className="peer sr-only"
        onChange={handleSelect}
      />
      {/* Ô chọn tệp gốc hiện chữ tiếng Anh của trình duyệt nên ẩn đi, dùng nhãn làm nút */}
      <div className="flex flex-wrap items-center gap-3">
        <label
          htmlFor={inputId}
          className={`inline-flex min-h-11 sm:min-h-0 items-center rounded-full border border-slate-300 bg-surface-container-lowest px-4 py-2 text-sm font-semibold text-on-surface peer-focus-visible:ring-2 peer-focus-visible:ring-primary ${
            disabled || files.length >= maxFiles
              ? "cursor-not-allowed opacity-60"
              : "cursor-pointer hover:bg-surface-container-low"
          }`}
        >
          + Chọn tệp
        </label>
        <span id={`${inputId}-help`} className="text-xs text-on-surface-variant">
          {maxFiles <= 0
            ? `Báo cáo đã đủ ${MAX_VIOLATION_EVIDENCES} tệp minh chứng.`
            : maxFiles < MAX_VIOLATION_EVIDENCES
              ? `JPG, PNG, PDF · thêm tối đa ${maxFiles} tệp, 5 MB mỗi tệp`
              : `JPG, PNG, PDF · tối đa ${maxFiles} tệp, 5 MB mỗi tệp`}
        </span>
      </div>
      {files.length > 0 ? (
        <ul className="space-y-1.5">
          {files.map((file, index) => (
            <li
              key={`${file.name}-${file.size}-${index}`}
              className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200/90 px-3 py-1.5"
            >
              <span className="min-w-0 truncate text-sm text-on-surface">
                {file.name}{" "}
                <span className="text-xs text-on-surface-variant">{formatFileSize(file.size)}</span>
              </span>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="min-h-11 sm:min-h-0 shrink-0"
                disabled={disabled}
                onClick={() => removeAt(index)}
                aria-label={`Bỏ tệp ${file.name}`}
              >
                Bỏ
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? (
        <p role="alert" className="text-xs text-error font-medium whitespace-pre-line">
          {error}
        </p>
      ) : null}
    </div>
  );
}
