"use client";

import { useState } from "react";
import { ApiErrorAlert } from "./ApiErrorAlert";
import { Button } from "./Button";
import { ConfirmDialog } from "./ConfirmDialog";
import { toApiError } from "@/lib/axios";
import { useEndRoadmap } from "@/lib/end-roadmap-api";

// Nút kết thúc lộ trình đang học, dùng chung cho Gia sư và Phụ huynh (SCR-TUT-08, SCR-PAR-07)
export function EndRoadmapButton({
  roadmapId,
  studentName,
  onSuccess,
  onError,
}: {
  roadmapId: string;
  studentName: string | null;
  onSuccess: (message: string) => void;
  onError: (message: string) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const mutation = useEndRoadmap(roadmapId);

  async function confirm() {
    try {
      await mutation.mutateAsync();
      setIsOpen(false);
      onSuccess("Đã kết thúc lộ trình học.");
    } catch (error) {
      const { status, message } = toApiError(error);
      // Lộ trình đã đổi trạng thái: đóng hộp thoại và báo ở trang. Lỗi khác giữ lại để thử lại.
      if (status === 409 || status === 404) {
        setIsOpen(false);
        onError(message);
      }
    }
  }

  return (
    <>
      <Button
        variant="danger"
        className="min-h-11 sm:min-h-0"
        onClick={() => {
          mutation.reset();
          setIsOpen(true);
        }}
      >
        Kết thúc lộ trình
      </Button>
      <ConfirmDialog
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        onConfirm={confirm}
        isLoading={mutation.isPending}
        variant="warning"
        title="Kết thúc lộ trình?"
        confirmText="Kết thúc lộ trình"
        message={
          <div className="space-y-3 text-left">
            <p>
              Kết thúc lộ trình học{studentName && <> của {studentName}</>}? Các buổi học đã lên lịch sắp tới sẽ bị hủy
              và không thể ghi nhận thêm buổi mới. Không hoàn tác được.
            </p>
            <p>Các buổi bị hủy do kết thúc lộ trình không ảnh hưởng điểm uy tín của hai bên.</p>
            {mutation.isError ? <ApiErrorAlert error={mutation.error} /> : null}
          </div>
        }
      />
    </>
  );
}
