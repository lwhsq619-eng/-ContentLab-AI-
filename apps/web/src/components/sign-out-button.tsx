"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

/** 退出当前会话，用于登录页清掉浏览器里残留的其它账号。 */
export function SignOutButton({
  label = "退出当前账号",
  redirectTo,
}: {
  label?: string;
  /** 退出后跳到的干净地址，不传则原地刷新。 */
  redirectTo?: string;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  async function handleClick() {
    if (busy) return;
    setBusy(true);
    try {
      await fetch("/api/v1/auth/logout", { method: "POST" });
      if (redirectTo) {
        router.replace(redirectTo);
      }
      router.refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      className="mt-2 inline-flex items-center text-[12px] font-medium underline decoration-red-300 underline-offset-2 hover:decoration-red-500 disabled:opacity-60"
      disabled={busy}
      onClick={handleClick}
      type="button"
    >
      {busy ? "正在退出…" : label}
    </button>
  );
}
