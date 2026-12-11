// Lấy data từ ApiResponse<T>; success = false hoặc thiếu data thì ném ApiError (dùng chung mọi vai trò)
import { ApiError } from "@/lib/axios";
import type { ApiResponse } from "@/types/auth";

export async function unwrap<T>(
  response: Promise<{ data: ApiResponse<T> }>,
): Promise<T> {
  const { data } = await response;
  if (!data.success || data.data == null) {
    throw new ApiError(
      data.message ?? "Không thể thực hiện yêu cầu.",
      data.errors,
      null,
    );
  }
  return data.data;
}
