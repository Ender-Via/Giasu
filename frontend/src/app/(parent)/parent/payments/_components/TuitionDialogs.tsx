"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import {
  ApiErrorAlert, Button, ConfirmDialog, Input, InvoiceAmount, invoiceMonth, Modal,
} from "@/components";
import { toApiError } from "@/lib/axios";
import { formatMoney } from "@/lib/format";
import {
  PAYMENT_METHOD_LABELS, type CreatePaymentRequest, type PaymentMethod, type TuitionInvoiceItem,
} from "@/types/tuition-invoice";
import { useRecordTuitionPayment } from "../_lib/tuition-api";

const MAX_TRANSACTION_CODE = 100;
type PaymentFields = { method: PaymentMethod | ""; transactionCode: string };

export function RecordPaymentDialog({
  invoice, onClose, onResult,
}: {
  invoice: TuitionInvoiceItem;
  onClose: () => void;
  onResult: (message: string, role: "status" | "alert") => void;
}) {
  const mutation = useRecordTuitionPayment(invoice.id);
  const { register, control, resetField, handleSubmit, formState: { errors, isDirty } } =
    useForm<PaymentFields>({ defaultValues: { method: "", transactionCode: "" } });
  const method = useWatch({ control, name: "method" });
  const transactionCode = useWatch({ control, name: "transactionCode" });
  const [confirmation, setConfirmation] = useState<CreatePaymentRequest | null>(null);
  const [discard, setDiscard] = useState(false);
  const [apiError, setApiError] = useState<unknown>(null);

  function closeForm() {
    if (mutation.isPending) return;
    if (isDirty) setDiscard(true);
    else onClose();
  }

  async function record() {
    if (!confirmation || mutation.isPending) return;
    try {
      await mutation.mutateAsync(confirmation);
      onResult("Đã ghi nhận thanh toán. Gia sư sẽ xác nhận khi nhận được tiền.", "status");
    } catch (error) {
      const api = toApiError(error);
      if (api.status === 409 || api.status === 404) onResult(api.message, "alert");
      else {
        setApiError(error);
        setConfirmation(null);
      }
    }
  }

  const month = invoiceMonth(invoice.periodMonth);
  const radio = register("method", { required: "Vui lòng chọn phương thức thanh toán" });

  return (
    <>
      <Modal
        isOpen={!confirmation && !discard}
        title={`Ghi nhận thanh toán học phí tháng ${month}`}
        onClose={closeForm}
        className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
      >
        <form
          noValidate
          className="space-y-4"
          onSubmit={handleSubmit((fields) => {
            if (!fields.method) return;
            setApiError(null);
            setConfirmation(fields.method === "BankTransfer"
              ? { method: fields.method, transactionCode: fields.transactionCode.trim() }
              : { method: fields.method });
          })}
        >
          <ApiErrorAlert error={apiError} />
          <p>Số tiền: <InvoiceAmount invoice={invoice} /></p>
          <fieldset className="space-y-1" aria-describedby={errors.method ? "payment-method-error" : undefined}>
            <legend className="font-semibold">Phương thức thanh toán</legend>
            {Object.entries(PAYMENT_METHOD_LABELS).map(([value, label]) => (
              <label key={value} className="flex min-h-11 items-center gap-2">
                <input
                  type="radio"
                  value={value}
                  {...radio}
                  onChange={(event) => {
                    void radio.onChange(event);
                    if (value === "Cash") resetField("transactionCode");
                  }}
                />
                {label}
              </label>
            ))}
            {errors.method && <p id="payment-method-error" className="text-sm text-error">{errors.method.message}</p>}
          </fieldset>
          {method === "BankTransfer" && (
            <Input
              autoFocus
              required
              label="Mã giao dịch"
              helperText={`${transactionCode.length}/${MAX_TRANSACTION_CODE}`}
              error={errors.transactionCode?.message}
              {...register("transactionCode", {
                validate: (value) => {
                  if (!value.trim()) return "Vui lòng nhập mã giao dịch";
                  return value.length <= MAX_TRANSACTION_CODE || "Mã giao dịch không quá 100 ký tự";
                },
              })}
            />
          )}
          <p className="rounded-xl bg-surface-container-low p-3 text-sm">
            Chỉ ghi nhận sau khi đã trả tiền. Ghi nhận không sửa hay hủy được.
          </p>
          <div className="flex justify-end gap-2">
            <Button className="min-h-11" variant="outline" onClick={closeForm}>Hủy</Button>
            <Button className="min-h-11" type="submit">Ghi nhận</Button>
          </div>
        </form>
      </Modal>
      {confirmation && (
        <ConfirmDialog
          isOpen
          title="Xác nhận ghi nhận thanh toán"
          message={`Ghi nhận đã thanh toán ${formatMoney(invoice.amount)} học phí tháng ${month} cho gia sư ${invoice.counterpart.fullName}? Không sửa hay hủy được sau khi gửi.`}
          confirmText="Ghi nhận"
          isLoading={mutation.isPending}
          onClose={() => setConfirmation(null)}
          onConfirm={record}
        />
      )}
      {discard && (
        <ConfirmDialog
          isOpen
          title="Bỏ thông tin đã nhập?"
          message="Thông tin thanh toán bạn vừa nhập sẽ bị xóa."
          confirmText="Bỏ thay đổi"
          cancelText="Tiếp tục nhập"
          variant="danger"
          onClose={() => setDiscard(false)}
          onConfirm={onClose}
        />
      )}
    </>
  );
}
