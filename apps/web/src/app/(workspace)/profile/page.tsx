import { cookies } from "next/headers";

import { ProfileWorkspace } from "@/components/business-workspace";
import type { User } from "@/lib/auth";

export default async function ProfilePage() {
  const cookieHeader = (await cookies()).getAll().map(({ name, value }) => `${name}=${value}`).join("; ");
  const apiUrl = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  const response = await fetch(`${apiUrl}/api/v1/auth/me`, { headers: { cookie: cookieHeader }, cache: "no-store" });
  if (!response.ok) throw new Error(`无法加载个人资料（接口状态 ${response.status}）。`);
  return <ProfileWorkspace user={(await response.json()) as User} />;
}
