import { redirect } from "next/navigation";

import { AdminShell } from "@/components/admin-shell";
import { AdminWorkspace } from "@/components/admin-workspace";
import { fetchCurrentUser } from "@/lib/current-user";

export const dynamic = "force-dynamic";

export default async function AdminPage() {
  const user = await fetchCurrentUser();
  if (!user) redirect("/admin/login");
  if (user.role !== "admin") redirect("/admin/login?denied=1");

  return (
    <AdminShell account={user.email}>
      <AdminWorkspace account={user.email} />
    </AdminShell>
  );
}
