type ValidationIssue = { loc?: (string | number)[]; msg?: string };

type ErrorLike = {
  message?: string;
  code?: string;
  response?: { status?: number; data?: { detail?: unknown } };
};

/** Turn an API or network error into one sentence the user can read.
 *  FastAPI sends `detail` as a string, or as a list of issues for 422 responses. */
export function errorMessage(error: unknown, fallback = "Đã có lỗi xảy ra. Vui lòng thử lại."): string {
  const err = (error ?? {}) as ErrorLike;
  const status = err.response?.status;
  const detail = err.response?.data?.detail;

  if (!err.response) {
    if (err.code === "ECONNABORTED") return "Máy chủ phản hồi quá lâu. Vui lòng thử lại.";
    if (err.message === "Network Error" || err.code === "ERR_NETWORK") {
      return "Không kết nối được tới máy chủ. Kiểm tra mạng hoặc backend.";
    }
    return fallback;
  }
  if (status === 429) return typeof detail === "string" ? detail : "Bạn thao tác quá nhanh. Vui lòng đợi một chút.";
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return (detail as ValidationIssue[])
      .map((issue) => {
        const field = issue.loc?.filter((part) => part !== "body").join(".");
        return field ? `${field}: ${issue.msg ?? "không hợp lệ"}` : (issue.msg ?? "Dữ liệu không hợp lệ");
      })
      .join("; ");
  }
  if (status && status >= 500) return "Máy chủ đang gặp sự cố. Vui lòng thử lại sau.";
  return fallback;
}
