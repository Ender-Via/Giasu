"use client";

import { Fragment, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { useAuth } from "@/context/AuthContext";
import { toApiError } from "@/lib/axios";
import {
  MESSAGE_COUNTER_FROM,
  MESSAGE_MAX_LENGTH,
  POLL_FAILURES_BEFORE_WARNING,
  useConversation,
  useConversationMessages,
  useLoadOlderMessages,
  useMyConversations,
  useSendMessage,
} from "@/lib/conversations-api";
import {
  formatChatListTime,
  formatVietnamDateFromUtc,
  formatVietnamTime,
  getVietnamDateKey,
} from "@/lib/datetime";
import { EDUCATION_LEVEL_LABELS } from "@/types/catalog";
import type { ConversationItem, ConversationRequestSummary } from "@/types/conversation";
import {
  TUTOR_APPLICATION_STATUS_LABELS,
  TUTOR_APPLICATION_STATUS_TONES,
} from "@/types/tutor-application";
import { Avatar } from "../Avatar";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { ROLE_VIETNAMESE_LABELS } from "../DashboardLayout";
import { Textarea } from "../Form";
import { Icons } from "../Icons";
import { NoticeBanner } from "../NoticeBanner";
import { OverflowMenu } from "../OverflowMenu";
import { EmptyState, ErrorAlert, LoadingSpinner } from "../StateFeedback";

// SCR-COM-03 — Tin nhắn (FR-14, UC-05). page.tsx của Gia sư và Phụ huynh chỉ render component
// này. Không có trạng thái đã đọc, chấm chưa đọc hay thông báo cho tin nhắn (FR-14).
export default function ChatScreen() {
  return (
    <Suspense fallback={<LoadingSpinner label="Đang tải tin nhắn..." />}>
      <ChatScreenContent />
    </Suspense>
  );
}

function requestSummaryText(request: ConversationRequestSummary): string {
  return `${request.subjectName} · ${EDUCATION_LEVEL_LABELS[request.educationLevel] ?? request.educationLevel} — lớp ${request.studentGradeLevel}`;
}

function findMessageElement(container: HTMLElement, id: string): HTMLElement | null {
  for (const child of container.querySelectorAll<HTMLElement>("[data-message-id]")) {
    if (child.dataset.messageId === id) return child;
  }
  return null;
}

function ChatScreenContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const basePath = user ? `/${user.role.toLowerCase()}` : "";
  const chatPath = `${basePath}/chat`;
  const selectedId = searchParams.get("c");

  const conversations = useMyConversations();
  const conversation = useConversation(selectedId);

  const conversationError = conversation.isError ? toApiError(conversation.error) : null;
  const isMissingConversation = conversationError?.status === 404;

  // ?c không tồn tại hoặc ngoài phạm vi (404): hiện message rồi bỏ ?c khỏi URL
  const [notice, setNotice] = useState<string | null>(null);
  const [handledMissingId, setHandledMissingId] = useState<string | null>(null);
  if (!selectedId && handledMissingId !== null) {
    setHandledMissingId(null);
  } else if (
    selectedId &&
    isMissingConversation &&
    conversationError &&
    handledMissingId !== selectedId
  ) {
    setHandledMissingId(selectedId);
    setNotice(conversationError.message);
  }
  useEffect(() => {
    if (selectedId && isMissingConversation) {
      router.replace(chatPath, { scroll: false });
    }
  }, [selectedId, isMissingConversation, router, chatPath]);

  const items = conversations.data?.pages.flatMap((page) => page.items) ?? [];
  const totalCount = conversations.data?.pages[0]?.totalCount ?? 0;
  const emptyActionHref =
    user?.role === "Parent" ? "/parent/jobs" : "/tutor/applications";

  function openConversation(id: string) {
    setNotice(null);
    router.push(`${chatPath}?c=${id}`, { scroll: false });
  }

  const hasSelection = selectedId !== null && !isMissingConversation;

  return (
    <div className="py-6 space-y-4">
      <h1 className="text-2xl font-bold text-on-surface">Tin nhắn</h1>

      {notice ? (
        <NoticeBanner message={notice} role="alert" onClose={() => setNotice(null)} />
      ) : null}

      {conversations.isPending ? (
        <LoadingSpinner label="Đang tải cuộc trò chuyện..." />
      ) : conversations.data === undefined ? (
        <ErrorAlert
          title="Không tải được cuộc trò chuyện"
          message={toApiError(conversations.error).message}
          onRetry={() => void conversations.refetch()}
        />
      ) : totalCount === 0 && !hasSelection ? (
        <EmptyState
          title="Chưa có cuộc trò chuyện"
          message="Bạn chưa có cuộc trò chuyện nào. Hội thoại mở khi phụ huynh đã xem phiếu ứng tuyển."
          actionText={user?.role === "Parent" ? "Tin tìm gia sư" : "Ứng tuyển của tôi"}
          onAction={() => router.push(emptyActionHref)}
        />
      ) : (
        <div className="flex h-[calc(100dvh-11rem)] min-h-[26rem] overflow-hidden rounded-3xl border border-slate-200/90 bg-surface-container-lowest shadow-sm">
          {/* [1] Danh sách hội thoại; dưới lg chỉ hiện khi chưa chọn hội thoại */}
          <aside
            aria-label="Danh sách cuộc trò chuyện"
            className={`${hasSelection ? "hidden lg:flex" : "flex"} w-full lg:w-80 xl:w-96 shrink-0 flex-col border-slate-200/80 lg:border-r`}
          >
            {conversations.isError && !conversations.isFetching ? (
              <p role="alert" className="px-4 py-2 text-xs font-medium text-error border-b border-slate-200/80">
                Không làm mới được danh sách. Đang hiện dữ liệu cũ.
              </p>
            ) : null}
            <ul className="flex-1 overflow-y-auto divide-y divide-slate-200/80">
              {items.map((item) => (
                <li key={item.id}>
                  <ConversationRow
                    item={item}
                    active={item.id === selectedId}
                    onOpen={() => openConversation(item.id)}
                  />
                </li>
              ))}
            </ul>
            {conversations.hasNextPage ? (
              <div className="p-3 border-t border-slate-200/80">
                <Button
                  variant="outline"
                  size="sm"
                  className="w-full min-h-11 sm:min-h-0"
                  isLoading={conversations.isFetchingNextPage}
                  onClick={() => void conversations.fetchNextPage()}
                >
                  Tải thêm
                </Button>
              </div>
            ) : null}
          </aside>

          {/* [2]–[4] Hội thoại đang mở; dưới lg chỉ hiện khi có ?c */}
          <section
            aria-label="Cuộc trò chuyện"
            className={`${hasSelection ? "flex" : "hidden lg:flex"} flex-1 min-w-0 flex-col`}
          >
            {hasSelection && selectedId ? (
              <ConversationPanel
                key={selectedId}
                conversationId={selectedId}
                basePath={basePath}
                onBack={() => router.push(chatPath, { scroll: false })}
              />
            ) : (
              <div className="flex flex-1 items-center justify-center p-6 text-sm text-on-surface-variant">
                Chọn một cuộc trò chuyện.
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

// Một dòng ở [1]: bên kia + vai trò, tóm tắt tin, tin cuối cắt 1 dòng, thời gian
function ConversationRow({
  item,
  active,
  onOpen,
}: {
  item: ConversationItem;
  active: boolean;
  onOpen: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-current={active ? "true" : undefined}
      className={`w-full text-left px-4 py-3 min-h-11 transition-colors cursor-pointer ${
        active ? "bg-primary-fixed/40" : "hover:bg-surface-container-low"
      }`}
    >
      <span className="flex items-center gap-3">
        <Avatar name={item.counterpart.fullName} url={item.counterpart.avatarUrl} />
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline justify-between gap-2">
            <span className="min-w-0 truncate text-sm font-semibold text-on-surface">
              {item.counterpart.fullName}
              <span className="font-normal text-on-surface-variant">
                {" "}
                · {ROLE_VIETNAMESE_LABELS[item.counterpart.role]}
              </span>
            </span>
            {item.lastMessage ? (
              <span className="shrink-0 text-xs text-on-surface-variant">
                {formatChatListTime(item.lastMessage.sentAtUtc)}
              </span>
            ) : null}
          </span>
          <span className="block truncate text-xs text-on-surface-variant">
            {requestSummaryText(item.request)}
          </span>
          <span className="block truncate text-sm text-on-surface-variant">
            {item.lastMessage
              ? `${item.lastMessage.isMine ? "Bạn: " : ""}${item.lastMessage.content}`
              : "Chưa có tin nhắn"}
          </span>
        </span>
      </span>
    </button>
  );
}

interface ComposerValues {
  content: string;
}

const MESSAGE_VALIDATE = {
  length: (value: string) => {
    const length = value.trim().length;
    return (length >= 1 && length <= MESSAGE_MAX_LENGTH) || "Nội dung tin nhắn phải từ 1 đến 2000 ký tự.";
  },
};

// [2] đầu hội thoại, [3] tin nhắn, [4] ô soạn
function ConversationPanel({
  conversationId,
  basePath,
  onBack,
}: {
  conversationId: string;
  basePath: string;
  onBack: () => void;
}) {
  const conversation = useConversation(conversationId);
  const messages = useConversationMessages(conversationId);
  const loadOlder = useLoadOlderMessages(conversationId);
  const sendMessage = useSendMessage(conversationId);

  const scrollRef = useRef<HTMLDivElement>(null);
  const atBottomRef = useRef(true);
  const previousRef = useRef<{ first?: string; last?: string; height: number; firstTop: number }>({
    height: 0,
    firstTop: 0,
  });
  const [atBottom, setAtBottom] = useState(true);
  const [seenLastId, setSeenLastId] = useState<string | undefined>(undefined);

  const messageItems = useMemo(() => messages.data?.items ?? [], [messages.data]);
  const lastItem = messageItems[messageItems.length - 1];
  const lastId = lastItem?.id;

  // Đồng bộ mốc đã xem ngay khi đang ở cuối danh sách (kể cả lúc mới mở hội thoại)
  if (atBottom && lastId !== undefined && seenLastId !== lastId) {
    setSeenLastId(lastId);
  }
  const hasNewBelow = !atBottom && lastId !== undefined && lastId !== seenLastId;

  // Giữ vị trí cuộn: lần đầu xuống cuối; chèn tin cũ thì giữ nguyên vị trí dòng neo kể cả khi
  // trùng nhịp poll tin mới; tin mới tới mà đang ở cuối (hoặc tin của mình) thì tự cuộn xuống
  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    const first = messageItems[0]?.id;
    const last = messageItems[messageItems.length - 1]?.id;
    const previous = previousRef.current;
    if (previous.first === undefined && previous.last === undefined) {
      element.scrollTop = element.scrollHeight;
    } else {
      if (previous.first !== undefined && first !== previous.first) {
        const anchor = findMessageElement(element, previous.first);
        if (anchor) {
          element.scrollTop += anchor.offsetTop - previous.firstTop;
        } else {
          element.scrollTop += element.scrollHeight - previous.height;
        }
      }
      if (last !== previous.last) {
        const lastIsMine = messageItems[messageItems.length - 1]?.isMine ?? false;
        if (atBottomRef.current || lastIsMine) {
          element.scrollTop = element.scrollHeight;
          atBottomRef.current = true;
        }
      }
    }
    const firstTop = first ? (findMessageElement(element, first)?.offsetTop ?? 0) : 0;
    previousRef.current = { first, last, height: element.scrollHeight, firstTop };
  }, [messageItems]);

  function handleScroll() {
    const element = scrollRef.current;
    if (!element) return;
    const nearBottom = element.scrollHeight - element.scrollTop - element.clientHeight < 48;
    atBottomRef.current = nearBottom;
    setAtBottom(nearBottom);
    if (nearBottom) setSeenLastId(lastId);
  }

  function scrollToBottom() {
    const element = scrollRef.current;
    if (element) element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }

  const {
    register,
    handleSubmit,
    reset,
    getValues,
    setFocus,
    control,
    formState: { errors },
  } = useForm<ComposerValues>({ defaultValues: { content: "" } });
  const content = useWatch({ control, name: "content" }) ?? "";
  const [sendError, setSendError] = useState<string | null>(null);
  const wasSendingRef = useRef(false);

  useEffect(() => {
    if (wasSendingRef.current && !sendMessage.isPending && document.activeElement === document.body) {
      setFocus("content");
    }
    wasSendingRef.current = sendMessage.isPending;
  }, [sendMessage.isPending, setFocus]);

  function onSubmit(values: ComposerValues) {
    if (sendMessage.isPending) return;
    setSendError(null);
    const trimmed = values.content.trim();
    sendMessage.mutate(trimmed, {
      onSuccess: () => {
        if (getValues("content").trim() === trimmed) {
          reset({ content: "" });
        }
      },
      onError: (err) => setSendError(toApiError(err).message),
    });
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Enter gửi, Shift+Enter xuống dòng; bỏ qua khi bộ gõ tiếng Việt đang ghép chữ
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (!sendMessage.isPending) void handleSubmit(onSubmit)();
    }
  }

  const detail = conversation.data;
  const pollFailures = messages.data?.pollFailures ?? 0;
  const contentLength = content.trim().length;

  return (
    <>
      {/* [2] Đầu hội thoại */}
      <header className="flex items-start gap-2 border-b border-slate-200/80 px-3 py-3 sm:px-4">
        <button
          type="button"
          onClick={onBack}
          aria-label="Về danh sách cuộc trò chuyện"
          className="lg:hidden shrink-0 inline-flex h-11 w-11 items-center justify-center rounded-full text-on-surface-variant hover:bg-surface-container-low cursor-pointer"
        >
          <Icons.ChevronLeft />
        </button>
        {detail ? (
          <Avatar name={detail.counterpart.fullName} url={detail.counterpart.avatarUrl} />
        ) : null}
        {detail ? (
          <div className="flex-1 min-w-0 space-y-1">
            <p className="text-sm font-bold text-on-surface break-words">
              {detail.counterpart.fullName}
              <span className="font-normal text-on-surface-variant">
                {" "}
                · {ROLE_VIETNAMESE_LABELS[detail.counterpart.role]}
              </span>
            </p>
            <p className="text-xs text-on-surface-variant">{requestSummaryText(detail.request)}</p>
            <Badge tone={TUTOR_APPLICATION_STATUS_TONES[detail.applicationStatus]} size="sm">
              {TUTOR_APPLICATION_STATUS_LABELS[detail.applicationStatus]}
            </Badge>
          </div>
        ) : conversation.isError && !conversation.isFetching ? (
          <p className="flex-1 py-3 text-sm font-medium text-error">
            Không tải được cuộc trò chuyện
          </p>
        ) : (
          <p className="flex-1 py-3 text-sm text-on-surface-variant">Đang tải...</p>
        )}
        {detail ? (
          <OverflowMenu>
            <Link
              href={`${basePath}/reports/new?applicationId=${detail.applicationId}`}
              className="flex min-h-11 items-center rounded-xl px-3 text-sm font-medium text-error hover:bg-surface-container-low"
            >
              Báo cáo vi phạm
            </Link>
          </OverflowMenu>
        ) : null}
      </header>

      {conversation.isError && !conversation.isFetching ? (
        <div className="px-3 pt-3 sm:px-4">
          <ErrorAlert
            title={detail ? "Không làm mới được cuộc trò chuyện" : "Không tải được cuộc trò chuyện"}
            message={toApiError(conversation.error).message}
            onRetry={
              toApiError(conversation.error).status === 400 ||
              toApiError(conversation.error).status === 422
                ? undefined
                : () => {
                    void conversation.refetch();
                    if (messages.isError) void messages.refetch();
                  }
            }
          />
        </div>
      ) : null}

      {pollFailures >= POLL_FAILURES_BEFORE_WARNING ? (
        <p role="status" className="px-4 py-1.5 text-xs font-medium text-on-error-container bg-error-container/40">
          Mất kết nối, đang thử lại…
        </p>
      ) : null}

      {/* [3] Tin nhắn */}
      <div className="relative flex-1 min-h-0">
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="relative h-full overflow-y-auto px-3 py-4 sm:px-5 space-y-2"
          aria-live="polite"
        >
          {messages.isPending ? (
            <LoadingSpinner label="Đang tải tin nhắn..." />
          ) : messages.data === undefined ? (
            <ErrorAlert
              title="Không tải được tin nhắn"
              message={toApiError(messages.error).message}
              onRetry={() => void messages.refetch()}
            />
          ) : messageItems.length === 0 ? (
            <p className="py-10 text-center text-sm text-on-surface-variant">
              Hãy gửi lời chào đầu tiên.
            </p>
          ) : (
            <>
              {messages.data.hasMoreOlder ? (
                <div className="flex flex-col items-center gap-1 pb-2">
                  <Button
                    variant="outline"
                    size="sm"
                    isLoading={loadOlder.isPending}
                    onClick={() => loadOlder.mutate()}
                  >
                    Xem tin cũ hơn
                  </Button>
                  {loadOlder.isError ? (
                    <p role="alert" className="text-xs text-error">
                      {toApiError(loadOlder.error).message}
                    </p>
                  ) : null}
                </div>
              ) : null}
              {messageItems.map((message, index) => {
                const dayKey = getVietnamDateKey(message.sentAtUtc);
                const previousDayKey =
                  index > 0 ? getVietnamDateKey(messageItems[index - 1].sentAtUtc) : null;
                return (
                  <Fragment key={message.id}>
                    {dayKey !== previousDayKey ? (
                      <div className="flex items-center gap-3 py-2" role="separator">
                        <span className="h-px flex-1 bg-slate-200" />
                        <span className="text-xs font-medium text-on-surface-variant">
                          {formatVietnamDateFromUtc(message.sentAtUtc)}
                        </span>
                        <span className="h-px flex-1 bg-slate-200" />
                      </div>
                    ) : null}
                    <div
                      data-message-id={message.id}
                      className={`flex ${message.isMine ? "justify-end" : "justify-start"}`}
                    >
                      <div
                        className={`max-w-[85%] sm:max-w-[70%] rounded-2xl px-3.5 py-2 shadow-sm ${
                          message.isMine
                            ? "bg-primary text-on-primary rounded-br-md"
                            : "bg-surface-container-low text-on-surface rounded-bl-md"
                        }`}
                      >
                        {message.isMine ? <span className="sr-only">Bạn: </span> : null}
                        <p className="text-sm whitespace-pre-wrap break-words">{message.content}</p>
                        <p
                          className={`mt-0.5 text-right text-[11px] ${
                            message.isMine ? "text-on-primary/80" : "text-on-surface-variant"
                          }`}
                        >
                          {formatVietnamTime(message.sentAtUtc)}
                        </p>
                      </div>
                    </div>
                  </Fragment>
                );
              })}
            </>
          )}
        </div>
        {hasNewBelow ? (
          <button
            type="button"
            onClick={scrollToBottom}
            className="absolute bottom-3 left-1/2 -translate-x-1/2 min-h-11 sm:min-h-0 rounded-full bg-primary px-4 py-1.5 text-sm font-semibold text-on-primary shadow-md cursor-pointer"
          >
            Có tin mới ↓
          </button>
        ) : null}
      </div>

      {/* [4] Ô soạn hoặc dải chỉ đọc */}
      <div className="border-t border-slate-200/80 px-3 py-3 sm:px-4">
        {detail && !detail.canSend ? (
          <div className="space-y-2">
            {sendError ? (
              <p role="alert" className="text-xs font-medium text-error">
                {sendError}
              </p>
            ) : null}
            <p role="status" className="rounded-2xl bg-surface-container-low px-4 py-3 text-sm text-on-surface-variant">
              Phiếu ứng tuyển đã kết thúc, hội thoại chỉ còn để xem lại.
            </p>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="flex items-end gap-2" noValidate>
            <div className="flex-1 min-w-0">
              <Textarea
                aria-label="Nhập tin nhắn"
                placeholder="Nhập tin nhắn..."
                rows={2}
                maxLength={MESSAGE_MAX_LENGTH}
                disabled={!detail || sendMessage.isPending}
                error={errors.content?.message ?? sendError ?? undefined}
                onKeyDown={handleKeyDown}
                {...register("content", {
                  validate: MESSAGE_VALIDATE,
                  onChange: () => setSendError(null),
                })}
              />
              {contentLength > MESSAGE_COUNTER_FROM ? (
                <p className="mt-1 text-right text-xs text-on-surface-variant">
                  {contentLength}/{MESSAGE_MAX_LENGTH}
                </p>
              ) : null}
            </div>
            <Button
              type="submit"
              className="min-h-11 shrink-0"
              isLoading={sendMessage.isPending}
              disabled={!detail || sendMessage.isPending}
            >
              Gửi
            </Button>
          </form>
        )}
      </div>
    </>
  );
}
