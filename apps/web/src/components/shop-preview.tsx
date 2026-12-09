"use client";

import { useId, useMemo, useRef, useState } from "react";

type JsonRecord = Record<string, unknown>;

type Highlight = { title?: string; body?: string };
type DetailSection = { title?: string; body?: string };

export function ShopPreview({
  title,
  subtitle,
  badge,
  price,
  images,
  description,
  highlights,
  sellingPoints,
  notice,
  sections,
}: {
  title: string;
  subtitle?: string;
  badge?: string;
  price?: string;
  images: string[];
  description?: string;
  highlights?: Highlight[];
  sellingPoints?: string[];
  notice?: string;
  sections?: DetailSection[];
}) {
  const scroller = useRef<HTMLDivElement>(null);
  const [page, setPage] = useState(1);
  const [activeVariant, setActiveVariant] = useState(0);
  const uid = useId();

  const shots = useMemo(() => (images.length ? images : [""]), [images]);
  const featureCards = (highlights ?? []).slice(0, 3);
  const points = (sellingPoints ?? []).slice(0, 5);

  function src(path: string) {
    if (!path) return "";
    return `/api/v1/uploads/images/${path.split("/").pop()}`;
  }

  function onScroll() {
    const node = scroller.current;
    if (!node) return;
    const ratio = node.scrollTop / Math.max(node.scrollHeight - node.clientHeight, 1);
    const next = Math.min(shots.length, Math.max(1, Math.round(ratio * (shots.length - 1)) + 1));
    setPage(next);
  }

  return (
    <div className="mx-auto w-[392px] max-w-full">
      <div className="relative overflow-hidden rounded-[38px] border-[7px] border-[#141414] bg-black shadow-[0_40px_80px_-40px_rgba(20,16,12,0.8)]">
        {/* 状态栏 */}
        <div className="flex h-9 items-center justify-between bg-black px-5 text-[11px] font-medium text-white">
          <span className="tabular-nums">09:58</span>
          <div className="flex items-center gap-1.5 text-[10px]">
            <span className="tracking-tight">5G</span>
            <span className="h-2.5 w-4 rounded-[2px] border border-white/70 p-[1px]">
              <span className="block h-full w-3/4 rounded-[1px] bg-white/90" />
            </span>
          </div>
        </div>

        <div
          className="relative h-[700px] overflow-y-auto overscroll-contain bg-[#0b0b0c] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
          onScroll={onScroll}
          ref={scroller}
        >
          {/* 首屏主图 */}
          <section className="relative">
            <div className="relative h-[430px] w-full overflow-hidden bg-[#dfe3e6]">
              {shots[0] ? (
                <img src={src(shots[0])} alt={title} className="h-full w-full object-cover" />
              ) : (
                <div className="flex h-full w-full items-center justify-center bg-[linear-gradient(160deg,#eef1f4,#d9dee3)] text-[11px] text-[#8b929a]">
                  暂无主图
                </div>
              )}
              <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(180deg,rgba(0,0,0,0.28),transparent_26%,transparent_58%,rgba(0,0,0,0.55))]" />

              {/* 顶部操作 */}
              <div className="absolute inset-x-0 top-0 flex items-start justify-between px-3.5 pt-3.5">
                <button
                  className="flex h-9 w-9 items-center justify-center rounded-full bg-black/45 text-white backdrop-blur"
                  type="button"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M15 5l-7 7 7 7" />
                  </svg>
                </button>
                <div className="flex flex-col items-end gap-2">
                  <span className="flex items-center gap-1.5 rounded-full bg-black/45 px-3 py-1.5 text-[11px] text-white backdrop-blur">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                      <path d="M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8M20 16v2.5a1.5 1.5 0 0 1-1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16" />
                      <circle cx="12" cy="12" r="2.6" />
                    </svg>
                    找相似
                  </span>
                  <span className="rounded-full bg-black/45 px-2.5 py-0.5 text-[11px] tabular-nums text-white/90 backdrop-blur">
                    {page}/{shots.length}
                  </span>
                </div>
              </div>

              {/* 标题压在主图上，模仿商详首屏 */}
              <div className="absolute inset-x-0 bottom-0 px-5 pb-5 text-white">
                {badge && (
                  <span className="inline-flex rounded-[4px] bg-[#ffb400] px-1.5 py-0.5 text-[10px] font-semibold text-[#1a1205]">
                    {badge}
                  </span>
                )}
                <h2 className="mt-2 text-[22px] font-semibold leading-[1.35] tracking-tight drop-shadow-sm">
                  {title || "商品详情"}
                </h2>
                {subtitle && <p className="mt-1 text-[12px] text-white/80">{subtitle}</p>}
              </div>
            </div>

            {/* 三个卖点卡 */}
            {featureCards.length > 0 && (
              <div className="grid grid-cols-3 gap-[3px] bg-black px-[3px] pb-[3px]">
                {featureCards.map((item, index) => (
                  <div
                    className="relative min-h-[118px] overflow-hidden rounded-[4px] bg-[linear-gradient(160deg,#f7f8f9,#e8ebee)] p-3"
                    key={`${item.title}-${index}`}
                  >
                    <span className="text-[9px] font-medium tracking-[0.12em] text-[#9a835f]">
                      0{index + 1}
                    </span>
                    <p className="mt-1 text-[12.5px] font-semibold leading-5 text-[#17191b]">
                      {String(item.title ?? "").slice(0, 12)}
                    </p>
                    <p className="mt-1 line-clamp-4 text-[9.5px] leading-[1.55] text-[#5c6165]">
                      {String(item.body ?? "")}
                    </p>
                    <span className="pointer-events-none absolute -right-4 -top-4 h-12 w-12 rounded-full bg-white/50 blur-xl" />
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* 分界条 */}
          <div className="flex items-center gap-3 bg-black px-4 py-4">
            <span className="h-px flex-1 bg-white/16" />
            <span className="text-[10.5px] tracking-[0.08em] text-white/55">
              以下为商品图及真实用户评价晒图
            </span>
            <span className="h-px flex-1 bg-white/16" />
          </div>

          {/* 商品图 / 详情图堆叠 */}
          {shots.length > 1 && (
            <div className="space-y-[3px] bg-black">
              {shots.slice(1).map((shot, index) => (
                <div className="relative bg-[#111]" key={`${uid}-shot-${index}`}>
                  {src(shot) ? (
                    <img src={src(shot)} alt={`${title} ${index + 2}`} className="w-full" />
                  ) : (
                    <div className="flex h-[320px] w-full items-center justify-center text-[11px] text-white/35">
                      第 {index + 2} 屏
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* 图文细节模块 */}
          {(sections ?? []).length > 0 && (
            <div className="space-y-[3px] bg-black">
              {(sections ?? []).slice(0, 4).map((section, index) => (
                <article className="bg-[#f7f4ee] px-5 py-6" key={`${uid}-section-${index}`}>
                  <p className="text-[9px] tracking-[0.22em] text-[#a9855a]">
                    DETAIL 0{index + 1}
                  </p>
                  <h3 className="mt-2 text-[18px] font-semibold tracking-tight text-[#1c1a17]">
                    {String(section.title ?? "")}
                  </h3>
                  <p className="mt-2 text-[11px] leading-[1.9] text-[#55514a]">{String(section.body ?? "")}</p>
                  <span className="mt-4 block h-px w-9 bg-[#c9b79a]" />
                </article>
              ))}
            </div>
          )}

          {/* 款式选择 */}
          <div className="bg-white px-4 py-4">
            <div className="flex items-center justify-between">
              <p className="text-[12px] font-semibold text-[#17191b]">选择款式</p>
              <span className="text-[10px] text-[#8a8f94]">共 {Math.min(shots.length, 3)} 款</span>
            </div>
            <div className="mt-3 flex gap-2 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
              {shots.slice(0, 3).map((shot, index) => (
                <button
                  key={`${uid}-variant-${index}`}
                  type="button"
                  onClick={() => setActiveVariant(index)}
                  className={`w-[78px] shrink-0 rounded-[6px] border-2 bg-[#f6f7f8] p-[3px] text-left transition ${
                    activeVariant === index ? "border-[#ff7a00]" : "border-transparent"
                  }`}
                >
                  <span className="block h-[74px] overflow-hidden rounded-[3px] bg-[#e9ecee]">
                    {src(shot) ? (
                      <img src={src(shot)} alt="" className="h-full w-full object-cover" />
                    ) : null}
                  </span>
                  <span className="mt-1 block truncate text-[9.5px] text-[#5c6165]">
                    款式 {index + 1}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* 卖点清单 */}
          <div className="bg-white px-4 pb-5">
            <div className="rounded-[8px] bg-[#f7f7f8] p-4">
              <p className="text-[12px] font-semibold text-[#17191b]">商品亮点</p>
              <ul className="mt-2 space-y-1.5">
                {points.map((point) => (
                  <li className="flex gap-2 text-[10.5px] leading-5 text-[#4d5257]" key={point}>
                    <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-[#ff7a00]" />
                    {point}
                  </li>
                ))}
              </ul>
            </div>
            {description && (
              <p className="mt-3 text-[10.5px] leading-6 text-[#6b7075]">{description}</p>
            )}
            {notice && <p className="mt-3 text-[9px] leading-5 text-[#a0a4a8]">{notice}</p>}
          </div>

          <div className="h-[92px] bg-[#f7f7f8]" />
        </div>

        {/* 底部购买栏 */}
        <div className="absolute inset-x-0 bottom-0 flex items-center gap-3 border-t border-white/5 bg-[#181818]/[0.96] px-4 py-3 backdrop-blur">
          <div className="min-w-0">
            <p className="text-[9.5px] text-white/55">平台加补后</p>
            <p className="flex items-baseline gap-0.5 text-white">
              <span className="text-[13px]">¥</span>
              <span className="text-[23px] font-semibold leading-none tabular-nums">{price || "—"}</span>
              <span className="ml-0.5 text-[9.5px] text-white/55">起</span>
            </p>
          </div>
          <div className="ml-auto flex items-center gap-1.5">
            <button
              type="button"
              className="rounded-full bg-[linear-gradient(90deg,#ffc400,#ffb000)] px-4 py-2.5 text-[12px] font-semibold text-[#231704] shadow-[0_6px_16px_-8px_rgba(255,180,0,0.9)]"
            >
              加入购物车
            </button>
            <button
              type="button"
              className="rounded-full bg-[linear-gradient(90deg,#ff6a00,#ff4d00)] px-4 py-2.5 text-[12px] font-semibold text-white shadow-[0_6px_16px_-8px_rgba(255,80,0,0.9)]"
            >
              领券购买
            </button>
          </div>
        </div>
      </div>
      <p className="mt-3 text-center text-[10.5px] text-muted">
        手机商详预览 · 实际发布时可替换为店铺真实价格与 SKU
      </p>
    </div>
  );
}
