import { notFound } from "next/navigation";

import { isAdminSurface } from "@/lib/surface";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "图语 · 管理后台",
  robots: { index: false, follow: false },
};

export default async function AdminLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  if (!(await isAdminSurface())) notFound();
  return children;
}
