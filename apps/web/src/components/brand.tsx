import Link from "next/link";

/**
 * 图语品牌标识：外框代表「图」，内部竖线代表声波，合成「图 + 语」。
 * 统一用同一个组件，避免各页面 Logo 写法不一致。
 */
export function BrandMark({
  tone = "solid",
  size = "md",
}: {
  tone?: "solid" | "inverse";
  size?: "sm" | "md";
}) {
  const box = size === "sm" ? "h-7 w-7 rounded-[8px]" : "h-9 w-9 rounded-[10px]";
  const icon = size === "sm" ? "h-4 w-4" : "h-5 w-5";
  const color = tone === "inverse" ? "bg-white text-brand" : "bg-brand text-white";

  return (
    <span className={`flex shrink-0 items-center justify-center ${box} ${color}`}>
      <svg
        aria-hidden="true"
        className={icon}
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={1.7}
        viewBox="0 0 24 24"
      >
        <rect height="15" rx="4" width="18" x="3" y="4.5" />
        <path d="M7.6 12h.01" />
        <path d="M10.6 9.6v4.8" />
        <path d="M13.4 10.6v2.8" />
        <path d="M16.4 12h.01" />
      </svg>
    </span>
  );
}

export function Brand({
  href = "/dashboard",
  tone = "solid",
  withSubtitle = true,
}: {
  href?: string;
  tone?: "solid" | "inverse";
  withSubtitle?: boolean;
}) {
  return (
    <Link className="inline-flex items-center gap-2.5" href={href}>
      <BrandMark tone={tone} />
      <span className="leading-tight">
        <span
          className={`block font-display text-[19px] font-semibold tracking-[0.02em] ${
            tone === "inverse" ? "text-white" : "text-ink"
          }`}
        >
          图语
        </span>
        {withSubtitle && (
          <span
            className={`block text-[10.5px] tracking-[0.14em] ${
              tone === "inverse" ? "text-white/55" : "text-muted/80"
            }`}
          >
            电商内容工作台
          </span>
        )}
      </span>
    </Link>
  );
}
