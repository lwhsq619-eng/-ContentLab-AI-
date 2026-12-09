import { surfaceHref } from "@/lib/surface";

/**
 * 用户端 / 管理端切换。两端是同一份构建的两个端口，
 * 用整页跳转而不是站内路由，否则会被端口守卫来回重定向。
 */
export async function SurfaceSwitch({ current }: { current: "user" | "admin" }) {
  const targets = [
    { key: "user" as const, label: "用户端", href: await surfaceHref("/login", "user") },
    { key: "admin" as const, label: "管理端", href: await surfaceHref("/admin/login", "admin") },
  ];

  return (
    <span className="inline-flex items-center gap-0.5 rounded-full border border-line-strong bg-white p-0.5 text-[11px]">
      {targets.map((target) => {
        const active = target.key === current;
        return (
          <a
            aria-current={active ? "page" : undefined}
            className={
              active
                ? "rounded-full bg-brand-soft px-2.5 py-1 font-medium text-brand"
                : "rounded-full px-2.5 py-1 text-muted hover:text-ink"
            }
            href={active ? undefined : target.href}
            key={target.key}
          >
            {target.label}
          </a>
        );
      })}
    </span>
  );
}
