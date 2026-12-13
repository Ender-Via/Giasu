import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { unwrap } from "@/lib/api-response";
import { apiClient } from "@/lib/axios";
import type { AdminDashboard, DashboardDateRange } from "@/types/admin-dashboard";
import type { ApiResponse } from "@/types/auth";

export function useAdminDashboard(range: DashboardDateRange) {
  return useQuery({
    queryKey: ["admin-dashboard", range],
    queryFn: ({ signal }) =>
      unwrap(apiClient.get<ApiResponse<AdminDashboard>>("/api/admin/dashboard", {
        params: range,
        signal,
      })),
    placeholderData: keepPreviousData,
    refetchOnWindowFocus: false,
    retry: false,
  });
}
