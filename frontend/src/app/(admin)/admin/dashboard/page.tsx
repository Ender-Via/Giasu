import { Suspense } from "react";
import { LoadingSpinner } from "@/components";
import { AdminDashboardScreen } from "./_components/AdminDashboardScreen";

export default function DashboardPage() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải số liệu..." />}>
      <AdminDashboardScreen />
    </Suspense>
  );
}
