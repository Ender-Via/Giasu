import { REQUEST_STATUS } from "../_lib/parent-request-display";
import type { RequestStatus } from "../_lib/parent-requests-api";
import { ParentJobsScreen } from "./_components/ParentJobsScreen";

export default async function ParentJobsPage({
  searchParams,
}: {
  searchParams: Promise<{ status?: string | string[]; result?: string | string[] }>;
}) {
  const { status, result } = await searchParams;
  const initialStatus = typeof status === "string" && Object.hasOwn(REQUEST_STATUS, status)
    ? status as RequestStatus
    : "";
  const message = result === "created"
    ? "Đã gửi tin. Tin hiển thị với gia sư sau khi Quản trị viên duyệt."
    : result === "updated" ? "Đã gửi lại tin để duyệt." : undefined;

  return <ParentJobsScreen key={initialStatus + (message ?? "")} initialStatus={initialStatus} initialMessage={message} />;
}
