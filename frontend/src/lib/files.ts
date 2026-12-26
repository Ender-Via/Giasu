// Kiểm tệp tải lên phía client trước khi gửi (ui-screens.md §4.5, D16); backend vẫn kiểm lại.
// Dùng chung cho mọi vai trò (frontend-conventions.md §1).

export const ALLOWED_FILE_TYPES = ["image/jpeg", "image/png", "application/pdf"];
const ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".pdf"];
export const FILE_INPUT_ACCEPT = ".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf";
export const MAX_FILE_BYTES = 5 * 1024 * 1024;

// Kiểm loại và dung lượng từng tệp; số tệp do nơi gọi kiểm theo giới hạn riêng của nó
export function validateFileTypesAndSizes(files: File[]): string[] {
  const errors: string[] = [];
  for (const file of files) {
    const name = file.name.toLowerCase();
    const typeOk =
      ALLOWED_FILE_TYPES.includes(file.type) ||
      ALLOWED_EXTENSIONS.some((extension) => name.endsWith(extension));
    if (!typeOk) {
      errors.push(`Tệp '${file.name}' không phải JPG, PNG hoặc PDF.`);
    } else if (file.size > MAX_FILE_BYTES) {
      errors.push(`Tệp '${file.name}' vượt quá 5 MB.`);
    }
  }
  return errors;
}

// 1258291 → "1,2 MB"; 819200 → "800 KB"
export function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} MB`;
  }
  return `${Math.max(1, Math.round(bytes / 1024)).toLocaleString("vi-VN")} KB`;
}

export function isPdfFileName(fileName: string): boolean {
  return fileName.toLowerCase().endsWith(".pdf");
}

export const AVATAR_INPUT_ACCEPT = ".jpg,.jpeg,.png,image/jpeg,image/png";
const MAX_AVATAR_BYTES = 2 * 1024 * 1024;

// Kiểm ảnh đại diện trước khi gửi, gồm cả việc trình duyệt giải mã được ảnh; trả null khi hợp lệ
export async function validateAvatarFile(file: File): Promise<string | null> {
  if (!/\.(jpe?g|png)$/i.test(file.name)) {
    return `Ảnh '${file.name}' không phải JPG hoặc PNG.`;
  }
  if (file.size > MAX_AVATAR_BYTES) {
    return `Ảnh '${file.name}' vượt quá 2 MB.`;
  }
  try {
    (await createImageBitmap(file)).close();
    return null;
  } catch {
    return `Ảnh '${file.name}' bị hỏng hoặc không đọc được.`;
  }
}
