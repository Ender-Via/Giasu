// Hook gọi API hội thoại (FR-14, SCR-COM-03). Gia sư và phụ huynh dùng chung nên đặt ở src/lib
// (frontend-conventions.md §1).
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import { apiClient } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";
import type {
  ConversationItem,
  ConversationPage,
  MessageItem,
  MessageList,
} from "@/types/conversation";

export const CONVERSATIONS_PAGE_SIZE = 20;
export const MESSAGES_PAGE_SIZE = 50;
export const MESSAGE_MAX_LENGTH = 2000;
export const MESSAGE_COUNTER_FROM = 1800;
export const MESSAGES_POLL_MS = 5_000; // D12
export const CONVERSATIONS_POLL_MS = 30_000;
export const POLL_FAILURES_BEFORE_WARNING = 3;

export const CONVERSATIONS_QUERY_KEY = ["conversations"] as const;
export const MY_CONVERSATIONS_QUERY_KEY = ["conversations", "mine"] as const;
export const conversationQueryKey = (id: string) => ["conversations", id] as const;
export const messagesQueryKey = (id: string) => ["conversations", id, "messages"] as const;

// Tin nhắn đã tải của một hội thoại, cũ trước mới sau. pollFailures đếm số lần polling lỗi liên
// tiếp để chỉ hiện dải "Mất kết nối" sau 3 lần, không báo lỗi mỗi 5 giây (SCR-COM-03 trạng thái)
export interface MessagesCache {
  items: MessageItem[];
  hasMoreOlder: boolean;
  pollFailures: number;
}

// Gộp tin theo id, giữ thứ tự thời gian gửi (sentAtUtc, rồi id như backend)
export function mergeMessages(current: MessageItem[], incoming: MessageItem[]): MessageItem[] {
  if (incoming.length === 0) return current;
  const byId = new Map<string, MessageItem>();
  for (const item of current) byId.set(item.id, item);
  for (const item of incoming) byId.set(item.id, item);
  return Array.from(byId.values()).sort((a, b) => {
    const diff = new Date(a.sentAtUtc).getTime() - new Date(b.sentAtUtc).getTime();
    if (diff !== 0) return diff;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
}

async function fetchMessages(
  conversationId: string,
  params: { after?: string; afterId?: string; before?: string; beforeId?: string }
): Promise<MessageList> {
  const res = await apiClient.get<ApiResponse<MessageList>>(
    `/api/conversations/${conversationId}/messages`,
    { params: { ...params, limit: MESSAGES_PAGE_SIZE } }
  );
  return res.data.data ?? { items: [], hasMore: false };
}

// Danh sách hội thoại, mới nhất trước; "Tải thêm" 20 hội thoại mỗi lần, làm mới mỗi 30 giây
export function useMyConversations() {
  return useInfiniteQuery({
    queryKey: MY_CONVERSATIONS_QUERY_KEY,
    initialPageParam: 1,
    queryFn: async ({ pageParam }) => {
      const res = await apiClient.get<ApiResponse<ConversationPage>>("/api/conversations/mine", {
        params: { page: pageParam, pageSize: CONVERSATIONS_PAGE_SIZE },
      });
      return (
        res.data.data ?? {
          items: [],
          page: pageParam,
          pageSize: CONVERSATIONS_PAGE_SIZE,
          totalCount: 0,
        }
      );
    },
    getNextPageParam: (lastPage) =>
      lastPage.page * lastPage.pageSize < lastPage.totalCount ? lastPage.page + 1 : undefined,
    refetchInterval: CONVERSATIONS_POLL_MS,
  });
}

// Đầu hội thoại: bên kia, tóm tắt tin, trạng thái phiếu, canSend
export function useConversation(id: string | null) {
  return useQuery({
    queryKey: conversationQueryKey(id ?? ""),
    queryFn: async () => {
      const res = await apiClient.get<ApiResponse<ConversationItem>>(`/api/conversations/${id}`);
      return res.data.data;
    },
    enabled: id !== null,
    retry: false,
  });
}

// Tin nhắn của hội thoại đang mở. Lần đầu tải 50 tin mới nhất; các lần sau (polling 5 giây, D12)
// chỉ lấy tin sau tin mới nhất đang có rồi gộp vào, loại trùng theo id. TanStack Query tự dừng
// polling khi tab ẩn (refetchIntervalInBackground = false) và gọi lại ngay khi tab hiện lại.
export function useConversationMessages(id: string | null) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: messagesQueryKey(id ?? ""),
    queryFn: async (): Promise<MessagesCache> => {
      const conversationId = id ?? "";
      const cached = queryClient.getQueryData<MessagesCache>(messagesQueryKey(conversationId));
      if (!cached) {
        const first = await fetchMessages(conversationId, {});
        return { items: first.items, hasMoreOlder: first.hasMore, pollFailures: 0 };
      }
      try {
        let items = cached.items;
        // Lấy tiếp khi backend báo còn tin (hasMore), tối đa vài vòng cho một lần polling
        for (let round = 0; round < 5; round += 1) {
          const newest = items[items.length - 1];
          const page = await fetchMessages(
            conversationId,
            newest ? { after: newest.sentAtUtc, afterId: newest.id } : {}
          );
          items = mergeMessages(items, page.items);
          if (!page.hasMore) break;
        }
        // Trong lúc chờ API, tin vừa gửi hoặc tin cũ hơn có thể đã được thêm vào cache: gộp lại
        const latest =
          queryClient.getQueryData<MessagesCache>(messagesQueryKey(conversationId)) ?? cached;
        return {
          items: mergeMessages(latest.items, items),
          hasMoreOlder: latest.hasMoreOlder,
          pollFailures: 0,
        };
      } catch {
        // Giữ tin đã có, chỉ tăng bộ đếm lỗi liên tiếp
        return { ...cached, pollFailures: cached.pollFailures + 1 };
      }
    },
    enabled: id !== null,
    retry: false,
    refetchInterval: MESSAGES_POLL_MS,
  });
}

// "Xem tin cũ hơn": before = tin cũ nhất đang có, chèn lên đầu
export function useLoadOlderMessages(id: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const conversationId = id ?? "";
      const cached = queryClient.getQueryData<MessagesCache>(messagesQueryKey(conversationId));
      const oldest = cached?.items[0];
      return fetchMessages(
        conversationId,
        oldest ? { before: oldest.sentAtUtc, beforeId: oldest.id } : {}
      );
    },
    onSuccess: (page) => {
      queryClient.setQueryData<MessagesCache>(messagesQueryKey(id ?? ""), (old) =>
        old
          ? { ...old, items: mergeMessages(old.items, page.items), hasMoreOlder: page.hasMore }
          : old
      );
    },
  });
}

function appendMessage(queryClient: QueryClient, conversationId: string, message: MessageItem) {
  queryClient.setQueryData<MessagesCache>(messagesQueryKey(conversationId), (old) =>
    old
      ? { ...old, items: mergeMessages(old.items, [message]) }
      : { items: [message], hasMoreOlder: false, pollFailures: 0 }
  );
}

// Gửi tin: thành công thì thêm vào cuối và làm mới danh sách hội thoại (tin cuối, thứ tự).
// Lỗi (ví dụ 409 phiếu vừa kết thúc) thì làm mới đầu hội thoại để chuyển sang chỉ đọc.
export function useSendMessage(id: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (content: string) => {
      const res = await apiClient.post<ApiResponse<MessageItem>>(
        `/api/conversations/${id}/messages`,
        { content }
      );
      return res.data.data;
    },
    onSuccess: (message) => {
      if (message && id) appendMessage(queryClient, id, message);
    },
    onError: () => {
      if (id) {
        void queryClient.invalidateQueries({ queryKey: conversationQueryKey(id), exact: true });
      }
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: MY_CONVERSATIONS_QUERY_KEY }),
  });
}
