"use client";

import { useCallback, useEffect, useState } from "react";

export interface Captcha {
  id: string;
  image: string;
}

export function useCaptcha() {
  const [captcha, setCaptcha] = useState<Captcha | null>(null);
  const [code, setCode] = useState("");

  const reload = useCallback(async () => {
    setCaptcha(null);
    setCode("");
    try {
      const response = await fetch("/api/v1/auth/captcha", { cache: "no-store" });
      if (!response.ok) return;
      const payload = (await response.json()) as Captcha;
      if (payload?.id && payload?.image) setCaptcha(payload);
    } catch {
      // 静默失败，用户点图片可重试
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  return {
    captcha,
    code,
    setCode,
    reload,
    unlocked: Boolean(captcha) && code.trim().length === 4,
  };
}
