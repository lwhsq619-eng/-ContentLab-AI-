"use client";

import type { ReactNode } from "react";

export function AdminShell({ children }: { children: ReactNode; account?: string }) {
  return <div className="min-h-screen bg-transparent">{children}</div>;
}
