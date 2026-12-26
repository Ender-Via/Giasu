import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";

const MY_AVATAR_QUERY_KEY = ["tutor-avatars", "mine"] as const;
const MY_AVATAR_URL = "/api/tutor-avatars/mine";

interface TutorAvatar {
  avatarUrl: string | null;
}

export function useMyAvatar() {
  return useQuery({
    queryKey: MY_AVATAR_QUERY_KEY,
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<TutorAvatar>>(MY_AVATAR_URL);
      return res.data.data;
    },
  });
}

export function useReplaceAvatar() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("file", file);
      const res = await apiClient.put<ApiResponse<TutorAvatar>>(MY_AVATAR_URL, formData);
      return res.data.data;
    },
    onSuccess: (avatar) => queryClient.setQueryData(MY_AVATAR_QUERY_KEY, avatar),
  });
}
