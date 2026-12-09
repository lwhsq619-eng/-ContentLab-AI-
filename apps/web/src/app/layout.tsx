import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "图语 · 内容工作台",
  description: "上传商品图生成详情页，用数字人把文案讲成视频。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
