import { DashboardOverview } from "@/components/dashboard-overview";
import { fetchCurrentUser } from "@/lib/current-user";

export default async function DashboardPage() {
  const user = await fetchCurrentUser();
  return <DashboardOverview email={user?.email ?? ""} />;
}
