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
import type { OpenConversationResponse, TutorApplicationStatus } from "@/types/tutor-application";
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

// SCR-TUT-06 và SCR-PAR-05: thao tác chat theo trạng thái phiếu (D26).
// - Viewed, TrialInvited, Hired → "Nhắn tin"
// - Rejected, NotHired, Withdrawn → "Xem tin nhắn" nếu đã có hội thoại (conversationId)
export function getMessageButtonLabel(
  status: TutorApplicationStatus,
  conversationId: string | null
): string | null {
  if (status === "Viewed" || status === "TrialInvited" || status === "Hired") {
    return "Nhắn tin";
  }
  if (
    (status === "Rejected" || status === "NotHired" || status === "Withdrawn") &&
    conversationId
  ) {
    return "Xem tin nhắn";
  }
  return null;
}

// Mở/tạo hội thoại từ phiếu ứng tuyển (SCR-TUT-06 hành vi 3; FR-14, S05-01).
// BE trả 409 nếu phiếu còn Pending hoặc đã đóng mà chưa có hội thoại.
export function useStartConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (applicationId: string) => {
      const res = await apiClient.post<ApiResponse<OpenConversationResponse>>("/api/conversations", {
        applicationId,
      });
      return res.data.data;
    },
    onSettled: async (conversation) => {
      await queryClient.invalidateQueries({ queryKey: ["tutor-applications"] });
      if (conversation) {
        await queryClient.invalidateQueries({ queryKey: MY_CONVERSATIONS_QUERY_KEY });
      }
    },
  });
}

// Tin nhắn đã tải của một hội thoại, cũ trước mới sau. pollFailures đếm số lần polling lỗi liên
// tiếp để chỉ hiện dải "Mất kết nối" sau 3 lần, không báo lỗi mỗi 5 giây (SCR-COM-03 trạng thái)
// syncCursor là tin mới nhất mà một lượt GET đã đồng bộ xong. Tin vừa POST được thêm vào items
// ngay nhưng không đẩy con trỏ, để polling không bỏ qua tin bên kia gửi trước đó.
export interface MessagesCache {
  items: MessageItem[];
  hasMoreOlder: boolean;
  pollFailures: number;
  syncCursor: MessageCursor | null;
}

export interface MessageCursor {
  sentAtUtc: string;
  id: string;
}

function lastCursor(items: MessageItem[], fallback: MessageCursor | null): MessageCursor | null {
  const last = items[items.length - 1];
  return last ? { sentAtUtc: last.sentAtUtc, id: last.id } : fallback;
}

// Phân tích mốc ISO UTC giữ nguyên độ chính xác đến micro giây (backend sắp xếp sent_at
// tới micro giây trước khi so id; Date.getTime() chỉ tới mili giây).
function parseUtcMicroseconds(iso: string): [number, number] {
  const match =
    /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:?\d{2})?$/i.exec(
      iso.trim()
    );
  if (!match) {
    const ms = new Date(iso).getTime();
    return [Number.isNaN(ms) ? 0 : ms, 0];
  }
  const [, datePart, timePart, fracPart = "", tzPart = ""] = match;
  const normalizedTz =
    tzPart && tzPart.length === 5 && !tzPart.includes(":")
      ? `${tzPart.slice(0, 3)}:${tzPart.slice(3)}`
      : tzPart || "Z";
  const baseMs = Date.parse(`${datePart}T${timePart}${normalizedTz}`);
  if (Number.isNaN(baseMs)) {
    const ms = new Date(iso).getTime();
    return [Number.isNaN(ms) ? 0 : ms, 0];
  }
  const micros = Number.parseInt((fracPart + "000000").slice(0, 6), 10);
  return [baseMs, micros];
}

// Gộp tin theo id, giữ thứ tự thời gian gửi (sentAtUtc tới micro giây, rồi id như backend)
export function mergeMessages(current: MessageItem[], incoming: MessageItem[]): MessageItem[] {
  if (incoming.length === 0) return current;
  const byId = new Map<string, MessageItem>();
  for (const item of current) byId.set(item.id, item);
  for (const item of incoming) byId.set(item.id, item);
  return Array.from(byId.values()).sort((a, b) => {
    const [aMs, aMicros] = parseUtcMicroseconds(a.sentAtUtc);
    const [bMs, bMicros] = parseUtcMicroseconds(b.sentAtUtc);
    if (aMs !== bMs) return aMs - bMs;
    if (aMicros !== bMicros) return aMicros - bMicros;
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
// chỉ lấy tin sau syncCursor (tin mới nhất đã GET) rồi gộp vào, loại trùng theo id. TanStack Query tự dừng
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
        return {
          items: first.items,
          hasMoreOlder: first.hasMore,
          pollFailures: 0,
          syncCursor: lastCursor(first.items, null),
        };
      }
      try {
        let fetched: MessageItem[] = [];
        let cursor = cached.syncCursor;
        let hasMoreOlderFromInitialFetch: boolean | undefined;
        // Lấy tiếp khi backend báo còn tin (hasMore), tối đa vài vòng cho một lần polling
        for (let round = 0; round < 5; round += 1) {
          const hasAfter = cursor !== null;
          const page = await fetchMessages(
            conversationId,
            cursor ? { after: cursor.sentAtUtc, afterId: cursor.id } : {}
          );
          // Chưa có mốc after: đây là 50 tin mới nhất, hasMore cho biết còn tin cũ hơn
          if (!hasAfter) hasMoreOlderFromInitialFetch = page.hasMore;
          fetched = mergeMessages(fetched, page.items);
          cursor = lastCursor(fetched, cursor);
          if (!hasAfter || !page.hasMore) break;
        }
        // Trong lúc chờ API, tin vừa gửi hoặc tin cũ hơn có thể đã được thêm vào cache: gộp lại
        const latest =
          queryClient.getQueryData<MessagesCache>(messagesQueryKey(conversationId)) ?? cached;
        return {
          items: mergeMessages(latest.items, fetched),
          hasMoreOlder: hasMoreOlderFromInitialFetch ?? latest.hasMoreOlder,
          pollFailures: 0,
          syncCursor: cursor,
        };
      } catch {
        // Giữ tin đã có (đọc cache mới nhất để không mất tin cũ vừa tải), chỉ tăng bộ đếm lỗi
        const latest =
          queryClient.getQueryData<MessagesCache>(messagesQueryKey(conversationId)) ?? cached;
        return { ...latest, pollFailures: latest.pollFailures + 1 };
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
      : { items: [message], hasMoreOlder: false, pollFailures: 0, syncCursor: null }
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
