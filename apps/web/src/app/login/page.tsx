import Link from "next/link";
import { redirect } from "next/navigation";

import { AuthAside } from "@/components/auth-aside";
import { AuthForm } from "@/components/auth-form";
import { Brand } from "@/components/brand";
import { SurfaceSwitch } from "@/components/surface-switch";
import { isAdminSurface } from "@/lib/surface";

export const dynamic = "force-dynamic";

export default async function LoginPage() {
  if (await isAdminSurface()) redirect("/admin/login");
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-canvas px-5 py-10">
      <div className="mb-4 flex w-full max-w-[960px] justify-end">
        <SurfaceSwitch current="user" />
      </div>
      <div className="grid w-full max-w-[960px] overflow-hidden rounded-[18px] border border-line bg-surface shadow-card lg:grid-cols-[1fr_1fr]">
        <AuthAside />

        <section className="px-7 py-12 sm:px-12 sm:py-14">
          <div className="mb-9 lg:hidden">
            <Brand href="/" />
          </div>

          <p className="eyebrow">欢迎回来</p>
          <h2 className="mt-2 font-display text-[30px] leading-tight text-ink">登录账号</h2>
          <div className="mt-7">
            <AuthForm mode="login" />
          </div>

          <p className="mt-7 text-sm text-muted">
            还没有账号？
            <Link className="ml-1 font-medium text-brass hover:underline" href="/register">
              立即注册
            </Link>
          </p>
        </section>
      </div>
    </main>
  );
}
