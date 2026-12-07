// Hook gọi API báo cáo vi phạm phía người gửi (FR-30, SCR-COM-04). Gia sư và phụ huynh dùng
// chung nên đặt ở src/lib (frontend-conventions.md §1).
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  CreateViolationReportRequest,
  ReportTargetApplication,
  SupplementViolationReportRequest,
  ViolationReportCreated,
  ViolationReportDetail,
  ViolationReportPage,
} from "@/types/violation-report";

export const VIOLATION_REPORTS_PAGE_SIZE = 20;
export const MAX_VIOLATION_EVIDENCES = 5; // BR-20
export const DESCRIPTION_MIN_LENGTH = 20;
export const DESCRIPTION_MAX_LENGTH = 2000;
export const SUPPLEMENT_NOTE_MAX_LENGTH = 1000;

export const VIOLATION_REPORTS_QUERY_KEY = ["violation-reports"] as const;
export const myViolationReportsQueryKey = (page: number) =>
  ["violation-reports", "mine", { page }] as const;
export const violationReportQueryKey = (id: string) => ["violation-reports", id] as const;
export const reportTargetQueryKey = (applicationId: string) =>
  ["tutor-applications", applicationId] as const;

// Bên còn lại của phiếu, để hiện "Báo cáo về" ở form (SCR-COM-04 [0])
export function useReportTargetApplication(applicationId: string | null) {
  return useQuery({
    queryKey: reportTargetQueryKey(applicationId ?? ""),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ReportTargetApplication>>(
        `/api/tutor-applications/${applicationId}`
      );
      return res.data.data;
    },
    enabled: applicationId !== null,
    retry: false,
  });
}

// Báo cáo đã gửi của mình, mới gửi trước, phân trang ở server
export function useMyViolationReports(page: number) {
  return useQuery({
    queryKey: myViolationReportsQueryKey(page),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ViolationReportPage>>(
        "/api/violation-reports/mine",
        { params: { page, pageSize: VIOLATION_REPORTS_PAGE_SIZE } }
      );
      return (
        res.data.data ?? {
          items: [],
          page,
          pageSize: VIOLATION_REPORTS_PAGE_SIZE,
          totalCount: 0,
        }
      );
    },
    placeholderData: keepPreviousData,
  });
}

// Chi tiết một báo cáo, kèm URL ký của minh chứng (hạn 60 phút, ui-screens.md §4.5)
export function useViolationReportDetail(id: string | null) {
  return useQuery({
    queryKey: violationReportQueryKey(id ?? ""),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ViolationReportDetail>>(
        `/api/violation-reports/${id}`
      );
      return res.data.data;
    },
    enabled: id !== null,
    retry: false,
  });
}

// Gửi báo cáo: multipart applicationId, category, description, files. Không đặt Content-Type
// bằng tay; interceptor của apiClient gỡ header JSON cho FormData (ui-screens.md §4.5)
export function useCreateViolationReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: CreateViolationReportRequest) => {
      const formData = new FormData();
      formData.append("applicationId", body.applicationId);
      formData.append("category", body.category);
      formData.append("description", body.description);
      for (const file of body.files) formData.append("files", file);
      const res = await apiClient.post<ApiResponse<ViolationReportCreated>>(
        "/api/violation-reports",
        formData
      );
      return res.data.data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: VIOLATION_REPORTS_QUERY_KEY }),
  });
}

// Bổ sung minh chứng khi NeedMoreEvidence: multipart note, files
export function useSupplementViolationReport(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: SupplementViolationReportRequest) => {
      const formData = new FormData();
      formData.append("note", body.note);
      for (const file of body.files) formData.append("files", file);
      const res = await apiClient.post<ApiResponse<ViolationReportCreated>>(
        `/api/violation-reports/${id}/supplement`,
        formData
      );
      return res.data.data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: VIOLATION_REPORTS_QUERY_KEY }),
  });
}
