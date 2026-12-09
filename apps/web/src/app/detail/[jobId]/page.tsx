import type { Metadata } from "next";

import { DetailWebViewer } from "@/components/detail-web-viewer";

export const metadata: Metadata = { title: "产品图册" };

export default async function DetailPagePreview({
  searchParams,
}: {
  searchParams: Promise<{ embed?: string }>;
}) {
  const { embed } = await searchParams;
  return <DetailWebViewer embedded={embed === "1"} />;
}
