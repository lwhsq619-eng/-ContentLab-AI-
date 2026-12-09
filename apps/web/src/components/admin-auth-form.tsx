"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { CaptchaRow } from "@/components/captcha-row";
import { getApiErrorMessage, type ApiErrorResponse, type User } from "@/lib/auth";
import { useCaptcha } from "@/lib/use-captcha";

interface AdminAuthFormProps {
  mode: "login" | "register";
}

export function AdminAuthForm({ mode }: AdminAuthFormProps) {
  const router = useRouter();
  const isRegister = mode === "register";
  const [account, setAccount] = useState("");
  const [password, setPassword] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { captcha, code, setCode, reload, unlocked } = useCaptcha();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!unlocked || isSubmitting) return;
    setError("");
    setIsSubmitting(true);

    try {
      const response = await fetch(
        isRegister ? "/api/v1/auth/admin-register" : "/api/v1/auth/admin-login",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: account,
            password,
            invite_code: isRegister ? inviteCode : undefined,
            captcha_id: captcha?.id,
            captcha_code: code,
          }),
        },
      );

      if (!response.ok) {
        const payload = (await response.json().catch(() => ({}))) as ApiErrorResponse;
        if (payload.error?.code === "captcha_invalid") {
          void reload();
        }
        setError(
          getApiErrorMessage(
            payload,
            isRegister ? "注册失败，请检查邀请码与填写内容。" : "登录失败，请检查账号和密码。",
          ),
        );
        return;
      }

      (await response.json().catch(() => null)) as User | null;
      router.replace("/admin");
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
        <label className="field" htmlFor={`admin-${mode}-account`}>
          管理员账号
        </label>
        <input
          autoComplete="username"
          className="input"
          id={`admin-${mode}-account`}
          minLength={3}
          name="account"
          onChange={(event) => setAccount(event.target.value)}
          placeholder="请输入管理员账号"
          required
          type="text"
          value={account}
        />
      </div>
      <div>
        <label className="field" htmlFor={`admin-${mode}-password`}>
          密码
        </label>
        <input
          autoComplete={isRegister ? "new-password" : "current-password"}
          className="input"
          id={`admin-${mode}-password`}
          minLength={8}
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          placeholder={isRegister ? "至少 8 位字符" : "请输入密码"}
          required
          type="password"
          value={password}
        />
      </div>
      {isRegister && (
        <div>
          <label className="field" htmlFor="admin-register-invite">
            邀请码
          </label>
          <input
            autoComplete="off"
            className="input"
            id="admin-register-invite"
            minLength={4}
            name="invite_code"
            onChange={(event) => setInviteCode(event.target.value)}
            placeholder="请输入管理员邀请码"
            required
            spellCheck={false}
            value={inviteCode}
          />
        </div>
      )}
      <CaptchaRow
        captcha={captcha}
        code={code}
        id={`admin-${mode}-captcha`}
        onCodeChange={setCode}
        onReload={() => void reload()}
      />
      {error && (
        <p aria-live="polite" className="notice-error">
          {error}
        </p>
      )}
      <button className="btn-primary mt-2 w-full" disabled={!unlocked || isSubmitting} type="submit">
        {isSubmitting ? "处理中…" : isRegister ? "创建管理员账号" : "进入管理后台"}
      </button>
    </form>
  );
}
