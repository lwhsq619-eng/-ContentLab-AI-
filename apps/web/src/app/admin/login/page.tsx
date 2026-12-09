import Link from "next/link";
import { redirect } from "next/navigation";

import { AdminAuthForm } from "@/components/admin-auth-form";
import { AdminAuthShell } from "@/components/admin-auth-shell";
import { SignOutButton } from "@/components/sign-out-button";
import { fetchCurrentUser } from "@/lib/current-user";

export const dynamic = "force-dynamic";

export default async function AdminLoginPage({
  searchParams,
}: {
  searchParams: Promise<{ denied?: string }>;
}) {
  const user = await fetchCurrentUser();
  if (user?.role === "admin") redirect("/admin");
  const { denied } = await searchParams;
  const otherAccount = user && user.role !== "admin" ? user.email : null;

  return (
    <AdminAuthShell
      footer={
        <p>
          还没有管理员账号？
          <Link className="ml-1 font-medium text-brand hover:underline" href="/admin/register">
            注册管理员
          </Link>
        </p>
      }
      subtitle="只允许管理员账号登录，普通用户请回到工作台。"
      title="管理后台登录"
    >
      {otherAccount ? (
        <div className="notice-error mb-4">
          <p>
            浏览器里还登录着普通账号 <span className="font-medium">{otherAccount}</span>
            ，后台只对管理员开放。
          </p>
          <p className="mt-1 text-[12px] leading-5 text-red-600/80">
            在下面用管理员账号登录会自动替换它，也可以先退出。
          </p>
          <SignOutButton redirectTo="/admin/login" />
        </div>
      ) : (
        denied === "1" && (
          <p className="notice-error mb-4">请先用管理员账号登录，普通账号无法进入后台。</p>
        )
      )}
      <AdminAuthForm mode="login" />
    </AdminAuthShell>
  );
}
