"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { getApiErrorMessage, type ApiErrorResponse, type User } from "@/lib/auth";

interface AuthFormProps {
  mode: "login" | "register";
}

interface Captcha {
  id: string;
  image: string;
}

export function AuthForm({ mode }: AuthFormProps) {
  const router = useRouter();
  const [account, setAccount] = useState("");
  const [password, setPassword] = useState("");
  const [captcha, setCaptcha] = useState<Captcha | null>(null);
  const [captchaCode, setCaptchaCode] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isRegister = mode === "register";

  const loadCaptcha = useCallback(async () => {
    setCaptcha(null);
    setCaptchaCode("");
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
    void loadCaptcha();
  }, [loadCaptcha]);

  const unlocked = Boolean(captcha) && captchaCode.trim().length === 4;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!unlocked || isSubmitting) return;
    setError("");
    setIsSubmitting(true);

    try {
      const response = await fetch(`/api/v1/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: account,
          password,
          captcha_id: captcha?.id,
          captcha_code: captchaCode,
        }),
      });

      if (!response.ok) {
        const payload = (await response.json().catch(() => ({}))) as ApiErrorResponse;
        if (payload.error?.code === "captcha_invalid") {
          void loadCaptcha();
        }
        setError(
          getApiErrorMessage(
            payload,
            isRegister ? "注册失败，请检查填写内容。" : "登录失败，请检查账号和密码。",
          ),
        );
        return;
      }

      (await response.json().catch(() => null)) as User | null;
      router.replace("/dashboard");
      router.refresh();
    } catch {
      setError("服务暂时不可用，请稍后重试。");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <form className="space-y-4" onSubmit={handleSubmit}>
      <div>
        <label className="field" htmlFor={`${mode}-account`}>
          账号
        </label>
        <input
          autoComplete="username"
          className="input"
          id={`${mode}-account`}
          minLength={3}
          name="account"
          onChange={(event) => setAccount(event.target.value)}
          placeholder="请输入账号"
          required
          type="text"
          value={account}
        />
      </div>
      <div>
        <label className="field" htmlFor={`${mode}-password`}>
          密码
        </label>
        <input
          autoComplete={isRegister ? "new-password" : "current-password"}
          className="input"
          id={`${mode}-password`}
          minLength={8}
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          placeholder={isRegister ? "至少 8 位字符" : "请输入密码"}
          required
          type="password"
          value={password}
        />
      </div>
      <div>
        <label className="field" htmlFor={`${mode}-captcha`}>
          验证码
        </label>
        <div className="flex items-center gap-2.5">
          <input
            autoComplete="off"
            className="input flex-1"
            id={`${mode}-captcha`}
            inputMode="text"
            maxLength={4}
            name="captcha"
            onChange={(event) => setCaptchaCode(event.target.value.toUpperCase())}
            placeholder="请输入验证码"
            required
            spellCheck={false}
            value={captchaCode}
          />
          <button
            aria-label="刷新验证码"
            className="h-11 w-[132px] shrink-0 overflow-hidden rounded-lg border border-line bg-brand-soft/70 transition hover:border-line-strong"
            onClick={() => void loadCaptcha()}
            title="看不清？点此换一张"
            type="button"
          >
            {captcha ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img alt="图形验证码" className="h-full w-full object-cover" src={captcha.image} />
            ) : (
              <span className="text-xs text-muted">加载中…</span>
            )}
          </button>
        </div>
      </div>
      {error && (
        <p aria-live="polite" className="notice-error">
          {error}
        </p>
      )}
      <button className="btn-primary mt-2 w-full" disabled={!unlocked || isSubmitting} type="submit">
        {isSubmitting ? "处理中…" : isRegister ? "注册并进入工作台" : "登录"}
      </button>
    </form>
  );
}
