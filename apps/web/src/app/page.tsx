import { redirect } from "next/navigation";

import { isAdminSurface } from "@/lib/surface";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  redirect((await isAdminSurface()) ? "/admin" : "/dashboard");
}
