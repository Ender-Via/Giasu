import type { BadgeTone } from "@/components";

export const INVOICE_STATUS_LABELS = {
  Unpaid: "Chưa thanh toán",
  Overdue: "Quá hạn",
  Paid: "Đã thanh toán",
} as const;

export type InvoiceStatus = keyof typeof INVOICE_STATUS_LABELS;

export const INVOICE_STATUS_TONES: Record<InvoiceStatus, BadgeTone> = {
  Unpaid: "warning",
  Overdue: "danger",
  Paid: "positive",
};

export const PAYMENT_METHOD_LABELS = {
  Cash: "Tiền mặt",
  BankTransfer: "Chuyển khoản",
} as const;

export type PaymentMethod = keyof typeof PAYMENT_METHOD_LABELS;

export interface CreatePaymentRequest {
  method: PaymentMethod;
  transactionCode?: string;
}

export interface PaymentSummary {
  id: string;
  amount: number;
  method: PaymentMethod;
  transactionCode: string | null;
  paidAtUtc: string;
  confirmedByTutorAtUtc: string | null;
}

export interface TuitionInvoiceItem {
  id: string;
  roadmapId: string;
  periodMonth: string;
  sessionCount: number;
  feePerSession: number;
  amount: number;
  dueDate: string;
  status: InvoiceStatus;
  studentName: string | null;
  studentGradeLevel: number;
  subjectName: string;
  counterpart: { fullName: string };
  payment: PaymentSummary | null;
}

export interface TuitionInvoicePage {
  items: TuitionInvoiceItem[];
  totalCount: number;
  page: number;
  pageSize: number;
}

export interface TuitionInvoiceDetail extends TuitionInvoiceItem {
  completedSessions: {
    id: string;
    scheduledStartAtUtc: string;
    scheduledEndAtUtc: string;
    taughtContent: string | null;
    confirmedAtUtc: string | null;
  }[];
}
