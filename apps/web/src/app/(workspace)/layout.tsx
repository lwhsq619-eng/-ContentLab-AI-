import { redirect } from "next/navigation";

import { WorkspaceShell } from "@/components/workspace-shell";
import { fetchCurrentUser } from "@/lib/current-user";
import { isAdminSurface } from "@/lib/surface";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  if (await isAdminSurface()) redirect("/admin");
  const user = await fetchCurrentUser();
  if (!user) redirect("/login");
  return <WorkspaceShell email={user.email}>{children}</WorkspaceShell>;
}
