"use client";

import type { Captcha } from "@/lib/use-captcha";

export function CaptchaRow({
  id,
  captcha,
  code,
  onCodeChange,
  onReload,
}: {
  id: string;
  captcha: Captcha | null;
  code: string;
  onCodeChange: (value: string) => void;
  onReload: () => void;
}) {
  return (
    <div>
      <label className="field" htmlFor={id}>
        验证码
      </label>
      <div className="flex items-center gap-2.5">
        <input
          autoComplete="off"
          className="input flex-1"
          id={id}
          inputMode="text"
          maxLength={4}
          name="captcha"
          onChange={(event) => onCodeChange(event.target.value.toUpperCase())}
          placeholder="请输入验证码"
          required
          spellCheck={false}
          value={code}
        />
        <button
          aria-label="刷新验证码"
          className="h-11 w-[132px] shrink-0 overflow-hidden rounded-lg border border-line bg-brand-soft/70 transition hover:border-line-strong"
          onClick={onReload}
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
  );
}
