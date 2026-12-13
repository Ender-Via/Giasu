import { Suspense } from "react";
import { LoadingSpinner } from "@/components";
import { ParentTuitionScreen } from "./_components/ParentTuitionScreen";

export default function PaymentsPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải học phí…" />}>
      <ParentTuitionScreen />
    </Suspense>
  );
}
