"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";

import { Brand } from "@/components/brand";

const NAV_GROUPS = [
  {
    title: "工作台",
    items: [{ href: "/dashboard", label: "总览" }],
  },
  {
    title: "创作",
    items: [
      { href: "/products", label: "商品详情页" },
      { href: "/apps", label: "AI 应用" },
      { href: "/avatar", label: "数字人口播" },
    ],
  },
  {
    title: "资产",
    items: [
      { href: "/catalog", label: "商品库" },
      { href: "/assets", label: "素材库" },
    ],
  },
  {
    title: "账户",
    items: [
      { href: "/billing", label: "订单与支付" },
      { href: "/credits", label: "点数流水" },
      { href: "/profile", label: "个人资料" },
    ],
  },
];

export function WorkspaceShell({ children, email }: { children: ReactNode; email: string }) {
  const pathname = usePathname();
  const router = useRouter();
  const [error, setError] = useState("");

  async function logout() {
    setError("");
    try {
      const response = await fetch("/api/v1/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("退出登录失败，请稍后重试。");
      router.replace("/login");
      router.refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "退出登录失败，请稍后重试。");
    }
  }

  return (
    <div className="min-h-screen md:flex">
      <aside className="relative overflow-hidden border-b border-line bg-surface/70 backdrop-blur-xl md:sticky md:top-0 md:flex md:h-screen md:w-[248px] md:shrink-0 md:flex-col md:border-b-0 md:border-r">
        <span className="pointer-events-none absolute -top-16 right-0 h-40 w-40 rounded-full bg-brass/10 blur-2xl" />
        <div className="flex items-center justify-between gap-3 px-5 py-5 md:px-6 md:py-7">
          <Brand />
          <button
            className="rounded-lg border border-line-strong px-2.5 py-1.5 text-xs text-muted transition hover:text-ink md:hidden"
            onClick={logout}
            type="button"
          >
            退出
          </button>
        </div>

        <nav className="flex gap-2 overflow-x-auto px-3 pb-3 md:flex-1 md:flex-col md:gap-6 md:overflow-visible md:px-4 md:pb-6">
          {NAV_GROUPS.map((group) => (
            <div className="flex shrink-0 items-center gap-1 md:flex-col md:items-stretch md:gap-1" key={group.title}>
              <p className="hidden px-2.5 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted/55 md:block">
                {group.title}
              </p>
              {group.items.map((item) => {
                const active = pathname === item.href;
                return (
                  <Link
                    aria-current={active ? "page" : undefined}
                    className={`relative shrink-0 rounded-[9px] px-3 py-2 text-[13.5px] transition md:px-3 md:py-2.5 ${
                      active
                        ? "bg-canvas font-medium text-ink shadow-[inset_2px_0_0_0_#a9855a] md:pl-[13px]"
                        : "text-muted hover:bg-canvas/70 hover:text-ink"
                    }`}
                    href={item.href}
                    key={item.href}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="hidden border-t border-line px-5 py-5 md:block">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-line bg-canvas font-display text-[12px] text-brand">
              {email.slice(0, 1).toUpperCase()}
            </span>
            <p className="min-w-0 flex-1 truncate text-[11.5px] text-muted">{email}</p>
          </div>
          <button
            className="mt-3 text-xs font-medium text-muted transition hover:text-brass"
            onClick={logout}
            type="button"
          >
            退出登录
          </button>
        </div>
        {error && <p className="px-5 pb-3 text-xs text-[#8c3b22]">{error}</p>}
      </aside>

      <main className="min-w-0 flex-1">
        <div className="mx-auto max-w-[1220px] px-5 py-8 sm:px-8 sm:py-10">{children}</div>
      </main>
    </div>
  );
}
