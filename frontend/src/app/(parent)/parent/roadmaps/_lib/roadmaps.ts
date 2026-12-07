import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import { NOTIFICATIONS_QUERY_KEY } from "@/lib/notifications-api";
import type { ApiResponse } from "@/types/auth";
import { unwrap } from "../../_lib/api-response";
export const isRoadmapId = (id: string) =>
  /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id);
export type Status = "Draft" | "PendingParent" | "Active" | "Ended";
export const labels: Record<Status, string> = {
  Draft: "Nháp",
  PendingParent: "Chờ phụ huynh duyệt",
  Active: "Đang học",
  Ended: "Đã kết thúc",
};
export interface Item {
  id: string;
  status: Status;
  studentName: string;
  studentGradeLevel: number;
  subjectName: string;
  counterpart: {
    fullName: string;
  };
  startDate: string;
  feePerSession: number;
  updatedAtUtc: string;
}
export interface Page {
  items: Item[];
  totalCount: number;
  page: number;
  pageSize: number;
}
export interface Detail {
  id: string;
  status: Status;
  goal: string;
  scheduleSlots: {
    dayOfWeek: number;
    startTime: string;
    endTime: string;
  }[];
  scheduleNote: string | null;
  feePerSession: number;
  startDate: string;
  endDate: string | null;
  parentFeedback: string | null;
  planItems: {
    id: string;
    weekNumber: number;
    plannedContent: string;
    plannedSessions: number;
    isDone: boolean;
  }[];
  relation: {
    subjectName: string;
    studentName: string;
    studentGradeLevel: number;
    educationLevel: string;
    teachingMode: string;
    province: string | null;
    ward: string | null;
    address: string | null;
    requirements: string;
    sessionsPerWeek: number;
    counterpart: {
      fullName: string;
      phone: string;
    };
  };
}
export function useRoadmaps(status: Status | "", page: number) {
  return useQuery({
    queryKey: ["learning-roadmaps", "mine", status, page],
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<Page>>("/api/learning-roadmaps/mine", {
          params: { status: status || undefined, page, pageSize: 20 },
        }),
      ),
  });
}
export function useRoadmap(id: string) {
  return useQuery({
    queryKey: ["learning-roadmaps", "detail", id],
    queryFn: () =>
      unwrap(
        apiClient.get<ApiResponse<Detail>>("/api/learning-roadmaps/" + id),
      ),
    enabled: isRoadmapId(id),
    retry: false,
  });
}
export function useDecision(id: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ feedback }: { feedback?: string }) =>
      unwrap(
        apiClient.post<
          ApiResponse<{
            id: string;
            status: Status;
          }>
        >(
          "/api/learning-roadmaps/" +
            id +
            (feedback === undefined ? "/approve" : "/request-changes"),
          feedback === undefined ? undefined : { feedback },
        ),
      ),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: ["learning-roadmaps"] });
      void client.invalidateQueries({ queryKey: NOTIFICATIONS_QUERY_KEY });
    },
  });
}
