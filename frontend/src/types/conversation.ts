// Kiểu phản chiếu DTO hội thoại của backend (FR-14, SCR-COM-03).
import type { EducationLevel } from "./catalog";
import type { TutorApplicationStatus } from "./tutor-application";

export interface ConversationCounterpart {
  fullName: string;
  role: "Tutor" | "Parent";
  avatarUrl: string | null;
}

export interface ConversationRequestSummary {
  subjectName: string;
  educationLevel: EducationLevel;
  studentGradeLevel: number;
}

export interface LastMessage {
  content: string;
  sentAtUtc: string;
  isMine: boolean;
}

// Một dòng của GET /api/conversations/mine và GET /api/conversations/{id}
export interface ConversationItem {
  id: string;
  applicationId: string;
  applicationStatus: TutorApplicationStatus;
  canSend: boolean;
  counterpart: ConversationCounterpart;
  request: ConversationRequestSummary;
  lastMessage: LastMessage | null;
}

export interface ConversationPage {
  items: ConversationItem[];
  page: number;
  pageSize: number;
  totalCount: number;
}

export interface MessageItem {
  id: string;
  content: string;
  sentAtUtc: string;
  isMine: boolean;
}

// GET /api/conversations/{id}/messages — luôn trả cũ trước, mới sau
export interface MessageList {
  items: MessageItem[];
  hasMore: boolean;
}
