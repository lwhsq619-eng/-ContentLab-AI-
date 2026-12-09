import { apiErrorMessage } from "@/lib/i18n";

type ErrorPayload = { error?: { code?: string; message?: string } };

export async function apiRequest<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  const raw = response.status === 204 ? "" : await response.text();
  let payload: unknown = {};

  if (raw) {
    try {
      payload = JSON.parse(raw);
    } catch {
      throw new Error(
        response.ok
          ? "服务返回了异常数据，请稍后重试。"
          : `服务暂时不可用（HTTP ${response.status}），请稍后重试。`,
      );
    }
  }

  if (!response.ok) {
    throw new Error(apiErrorMessage(payload as ErrorPayload, "请求未能完成，请稍后重试。"));
  }

  return payload as T;
}
