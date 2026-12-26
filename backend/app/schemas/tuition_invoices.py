from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.recruitment import clean_text
from app.schemas.tutor_search import PageQuery

InvoiceStatus = Literal["Unpaid", "Overdue", "Paid"]
PaymentMethod = Literal["Cash", "BankTransfer"]

VALID_INVOICE_STATUSES: tuple[InvoiceStatus, ...] = ("Unpaid", "Overdue", "Paid")
VALID_PAYMENT_METHODS: tuple[PaymentMethod, ...] = ("Cash", "BankTransfer")


class TuitionInvoiceQuery(PageQuery):
    status: InvoiceStatus | None = None
    roadmapId: UUID | None = None

    @field_validator("status", mode="before")
    @classmethod
    def check_status(cls, value: object) -> object:
        if value in (None, ""):
            return None
        if value not in VALID_INVOICE_STATUSES:
            raise ValueError("Trạng thái (status) phải là Unpaid, Overdue hoặc Paid.")
        return value

    @field_validator("roadmapId", mode="before")
    @classmethod
    def check_roadmap_id(cls, value: object) -> object:
        if value in (None, ""):
            return None
        if isinstance(value, UUID):
            return value
        if isinstance(value, str):
            try:
                return UUID(value)
            except ValueError as error:
                raise ValueError("Mã lộ trình (roadmapId) không hợp lệ.") from error
        raise ValueError("Mã lộ trình (roadmapId) không hợp lệ.")


class CreatePaymentRequest(BaseModel):
    method: PaymentMethod
    transactionCode: Annotated[str, Field(max_length=100)] | None = None

    @field_validator("method", mode="before")
    @classmethod
    def check_method(cls, value: object) -> object:
        if value not in VALID_PAYMENT_METHODS:
            raise ValueError("Phương thức thanh toán (method) phải là Cash hoặc BankTransfer.")
        return value

    @field_validator("transactionCode", mode="before")
    @classmethod
    def check_transaction_code_text(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError("Mã giao dịch (transactionCode) không hợp lệ.")
        cleaned = clean_text(value)
        if cleaned is not None and len(cleaned) > 100:
            raise ValueError("Mã giao dịch (transactionCode) tối đa 100 ký tự.")
        return cleaned

    @model_validator(mode="after")
    def require_code_for_bank_transfer(self) -> "CreatePaymentRequest":
        if self.method == "BankTransfer" and not self.transactionCode:
            raise ValueError("Mã giao dịch (transactionCode) phải từ 1 đến 100 ký tự.")
        return self


class InvoiceCounterpart(BaseModel):
    fullName: str


class PaymentSummary(BaseModel):
    id: UUID
    amount: int
    method: PaymentMethod
    transactionCode: str | None
    paidAtUtc: datetime
    confirmedByTutorAtUtc: datetime | None


class PaymentCreated(PaymentSummary):
    invoiceId: UUID


class ConfirmPaymentResult(BaseModel):
    id: UUID
    invoiceId: UUID
    confirmedByTutorAtUtc: datetime


class CompletedSessionSummary(BaseModel):
    id: UUID
    scheduledStartAtUtc: datetime
    scheduledEndAtUtc: datetime
    taughtContent: str | None
    confirmedAtUtc: datetime | None


class TuitionInvoiceItem(BaseModel):
    id: UUID
    roadmapId: UUID
    periodMonth: date
    sessionCount: int
    feePerSession: int
    amount: int
    dueDate: date
    status: InvoiceStatus
    studentName: str | None
    studentGradeLevel: int
    subjectName: str
    counterpart: InvoiceCounterpart
    payment: PaymentSummary | None
    createdAtUtc: datetime


class TuitionInvoicePage(PageQuery):
    items: list[TuitionInvoiceItem]
    totalCount: int


class TuitionInvoiceDetail(TuitionInvoiceItem):
    completedSessions: list[CompletedSessionSummary]
