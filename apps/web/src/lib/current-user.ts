import { cookies } from "next/headers";

import type { User } from "@/lib/auth";

/** 以当前请求的 Cookie 调用后端 /auth/me，未登录返回 null。 */
export async function fetchCurrentUser(): Promise<User | null> {
  const cookieHeader = (await cookies())
    .getAll()
    .map(({ name, value }) => `${name}=${value}`)
    .join("; ");
  const apiUrl = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  const response = await fetch(`${apiUrl}/api/v1/auth/me`, {
    headers: { cookie: cookieHeader },
    cache: "no-store",
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`无法加载当前登录用户（接口状态 ${response.status}）。`);
  return (await response.json()) as User;
}
