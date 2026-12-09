import type { ReactNode } from "react";

import { BrandMark } from "@/components/brand";
import { SurfaceSwitch } from "@/components/surface-switch";

export function AdminAuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-canvas px-5 py-12">
      <div className="w-full max-w-[440px]">
        <div className="mb-8 flex items-center gap-2.5">
          <BrandMark />
          <span className="leading-tight">
            <span className="block text-[17px] font-semibold tracking-tight text-ink">图语</span>
            <span className="block text-[11px] text-muted">管理后台</span>
          </span>
          <span className="ml-auto">
            <SurfaceSwitch current="admin" />
          </span>
        </div>

        <div className="card p-7 sm:p-8">
          <h1 className="text-[22px] font-semibold tracking-tight text-ink">{title}</h1>
          {subtitle && <p className="mt-2 text-sm leading-6 text-muted">{subtitle}</p>}
          <div className="mt-6">{children}</div>
        </div>

        {footer && <div className="mt-6 text-sm text-muted">{footer}</div>}
      </div>
    </main>
  );
}
