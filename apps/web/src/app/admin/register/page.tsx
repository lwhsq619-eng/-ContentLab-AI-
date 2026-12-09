import Link from "next/link";
import { redirect } from "next/navigation";

import { AdminAuthForm } from "@/components/admin-auth-form";
import { AdminAuthShell } from "@/components/admin-auth-shell";
import { fetchCurrentUser } from "@/lib/current-user";

export const dynamic = "force-dynamic";

export default async function AdminRegisterPage() {
  const user = await fetchCurrentUser();
  if (user?.role === "admin") redirect("/admin");

  return (
    <AdminAuthShell
      footer={
        <p>
          已经有管理员账号？
          <Link className="ml-1 font-medium text-brand hover:underline" href="/admin/login">
            直接登录
          </Link>
        </p>
      }
      subtitle="创建后即为管理员账号，可查看用户、订单、点数流水与任务。需要邀请码。"
      title="注册管理员账号"
    >
      <AdminAuthForm mode="register" />
    </AdminAuthShell>
  );
}
