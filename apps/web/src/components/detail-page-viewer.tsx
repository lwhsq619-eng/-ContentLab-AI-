"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { BrandMark } from "@/components/brand";
import { apiRequest as api } from "@/lib/http";

type FileItem = { index: number; name: string; kind: "image" | "video" };
type ListingColor = { name: string; image: string };
type Listing = {
  title: string;
  brand: string;
  price: number;
  original_price: number | null;
  stock: number;
  sold: number;
  colors: ListingColor[];
  tags: string[];
  hidden_images: string[];
};
type Job = {
  id: number;
  status: string;
  error: string | null;
  created_at: string;
  input_data: { app_id?: string; values?: Record<string, string>; listing?: Listing } | null;
  result: { files?: FileItem[]; output_kind?: string } | null;
};

const yuan = (value: number) =>
  `¥${value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export function DetailPageViewer() {
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params?.jobId);

  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [listing, setListing] = useState<Listing | null>(null);
  const [draft, setDraft] = useState<Listing | null>(null);
  const [saving, setSaving] = useState(false);
  const [current, setCurrent] = useState(1);
  const [colorIndex, setColorIndex] = useState(0);
  const [viewer, setViewer] = useState<number | null>(null);
  const [cartQty, setCartQty] = useState(0);
  const [drawer, setDrawer] = useState<"none" | "cart" | "settings" | "checkout" | "sku">("none");
  const [skuIntent, setSkuIntent] = useState<"cart" | "buy">("cart");
  const [qty, setQty] = useState(1);
  const [liked, setLiked] = useState(false);
  const [likeCount, setLikeCount] = useState(1284);
  const [toast, setToast] = useState("");
  const [orderNo, setOrderNo] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const allImages = useMemo(
    () => (job?.result?.files ?? []).filter((file) => file.kind === "image"),
    [job],
  );
  const images = useMemo(() => {
    const hidden = draft?.hidden_images ?? [];
    const visible = allImages.filter((file) => !hidden.includes(file.name));
    return visible.length ? visible : allImages;
  }, [allImages, draft?.hidden_images]);

  const srcOf = useCallback(
    (name: string) => `/api/v1/ai-apps/jobs/${jobId}/files/${name}`,
    [jobId],
  );

  useEffect(() => {
    if (!Number.isFinite(jobId) || jobId <= 0) {
      setError("任务编号不正确。");
      setLoading(false);
      return;
    }
    api<{ item: Job }>(`/api/v1/ai-apps/jobs/${jobId}`)
      .then(({ item }) => {
        setJob(item);
        const fallback = buildDefaultListing(item);
        const saved = item.input_data?.listing;
        setListing(saved ? mergeListing(fallback, saved) : fallback);
        setDraft(saved ? mergeListing(fallback, saved) : fallback);
      })
      .catch((caught) => {
        setError(caught instanceof Error ? caught.message : "任务加载失败。");
      })
      .finally(() => setLoading(false));
  }, [jobId]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 2200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (viewer === null) return;
      if (event.key === "Escape") setViewer(null);
      if (event.key === "ArrowRight") setViewer((index) => Math.min((index ?? 0) + 1, images.length - 1));
      if (event.key === "ArrowLeft") setViewer((index) => Math.max((index ?? 0) - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [viewer, images.length]);

  async function saveListing() {
    if (!draft) return;
    setSaving(true);
    try {
      const { item } = await api<{ item: Job }>(`/api/v1/ai-apps/jobs/${jobId}/listing`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...draft,
          colors: draft.colors.slice(0, 6),
          tags: draft.tags.slice(0, 6),
        }),
      });
      setJob(item);
      setListing(draft);
      setToast("上架信息已保存，预览已同步。");
      setDrawer("none");
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "保存失败，请重试。");
    } finally {
      setSaving(false);
    }
  }

  async function downloadAll() {
    if (!images.length) return;
    setToast("开始导出全部图片…");
    for (const [index, file] of images.entries()) {
      try {
        const response = await fetch(srcOf(file.name));
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `详情页-${jobId}-${String(index + 1).padStart(2, "0")}.${
          file.name.split(".").pop() || "png"
        }`;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
        await new Promise((resolve) => window.setTimeout(resolve, 220));
      } catch {
        setToast(`第 ${index + 1} 张导出失败，可右键另存。`);
        break;
      }
    }
    setToast("已导出全部图片。");
  }

  async function share() {
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      setToast("预览链接已复制，可直接发给同事。");
    } catch {
      setToast(url);
    }
  }

  function addCart() {
    setSkuIntent("cart");
    setDrawer("sku");
  }

  function buyNow() {
    setSkuIntent("buy");
    setDrawer("sku");
  }

  function confirmSku() {
    setCartQty((count) => count + qty);
    if (skuIntent === "buy") {
      setDrawer("checkout");
      return;
    }
    setToast(`已加入购物袋：${selectedColor} × ${qty}`);
    setDrawer("none");
  }

  function toggleLike() {
    setLiked((value) => {
      setLikeCount((count) => count + (value ? -1 : 1));
      return !value;
    });
  }

  function handleScroll(event: React.UIEvent<HTMLDivElement>) {
    const container = event.currentTarget;
    const probe = container.scrollTop + 120;
    const nodes = Array.from(container.querySelectorAll<HTMLElement>("[data-hero]"));
    let index = 0;
    nodes.forEach((node, nodeIndex) => {
      if (node.offsetTop <= probe) index = nodeIndex;
    });
    setCurrent(Math.min(index + 1, images.length));
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="skeleton h-40 w-full max-w-3xl" />
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="mx-auto flex min-h-screen max-w-lg flex-col items-center justify-center gap-4 px-6 text-center">
        <p className="font-display text-[24px] text-ink">详情页没打开</p>
        <p className="text-sm leading-6 text-muted">{error || "任务不存在。"}</p>
        <Link className="btn-primary" href="/apps">
          回到 AI 应用
        </Link>
      </div>
    );
  }

  if (!images.length) {
    return (
      <div className="mx-auto flex min-h-screen max-w-lg flex-col items-center justify-center gap-4 px-6 text-center">
        <p className="font-display text-[24px] text-ink">这条任务还没有成片</p>
        <p className="text-sm leading-6 text-muted">
          {job.status === "succeeded" ? "结果里没有图片。" : "等任务跑完，再打开详情页。"}
        </p>
        <Link className="btn-ghost" href="/apps">
          返回任务列表
        </Link>
      </div>
    );
  }

  const active: Listing = listing ?? buildDefaultListing(job);
  const hero = images[0];
  const gallery = images.slice(1);
  const colors = draft?.colors ?? active.colors;
  const activeColor = colors[Math.min(colorIndex, Math.max(colors.length - 1, 0))];
  const selectedColor = activeColor?.name ?? "默认配色";
  const subtotal = active.price * qty;
  const priceText =
    active.price % 1 === 0
      ? `¥${active.price.toLocaleString("zh-CN")}`
      : `¥${active.price.toFixed(2)}`;

  return (
    <div className="min-h-screen pb-10">
      <header className="sticky top-0 z-30 border-b border-line/80 bg-surface/80 backdrop-blur-xl">
        <div className="mx-auto flex h-14 max-w-[1240px] items-center gap-3 px-4 sm:px-6">
          <Link className="btn-ghost btn-sm" href="/apps">
            ← 返回
          </Link>
          <div className="hidden items-center gap-2 sm:flex">
            <BrandMark size="sm" />
            <span className="text-[13px] font-medium">商品详情页预览</span>
            <span className="chip-outline">AI 成片 · #{job.id}</span>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <button className="btn-ghost btn-sm" type="button" onClick={() => void share()}>
              分享链接
            </button>
            <button className="btn-ghost btn-sm hidden sm:inline-flex" type="button" onClick={() => void downloadAll()}>
              导出全部
            </button>
            <button
              className="btn-ghost btn-sm xl:hidden"
              type="button"
              onClick={() => setDrawer("settings")}
            >
              上架设置
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto mt-5 flex max-w-[1240px] items-start justify-center gap-6 px-3 sm:px-6">
        {/* 手机预览 */}
        <section className="w-full max-w-[430px]">
          <div className="overflow-hidden rounded-[30px] border border-line-strong bg-white shadow-[0_40px_90px_-50px_rgba(33,29,25,0.65)]">
            <div
              ref={scrollRef}
              onScroll={handleScroll}
              className="relative h-[calc(100vh-140px)] max-h-[880px] overflow-y-auto overscroll-contain bg-[#f4f4f4]"
            >
              {/* 顶部悬浮操作 */}
              <div className="pointer-events-none sticky top-0 z-20 flex items-start justify-between px-3 pt-3">
                <button
                  className="pointer-events-auto flex h-9 w-9 items-center justify-center rounded-full bg-black/55 text-white backdrop-blur"
                  type="button"
                  onClick={() => window.history.back()}
                  aria-label="返回"
                >
                  ←
                </button>
                <div className="flex flex-col items-end gap-2">
                  <span className="rounded-full bg-black/55 px-3 py-1 text-[11px] font-medium text-white backdrop-blur">
                    {current} / {images.length}
                  </span>
                  <button
                    className="pointer-events-auto rounded-full bg-black/55 px-3 py-1.5 text-[11px] text-white backdrop-blur"
                    type="button"
                    onClick={() => setViewer(current - 1)}
                  >
                    找相似
                  </button>
                </div>
              </div>

              {/* 商品主图与详情长图 */}
              <div className="-mt-12">
                {images.map((file, index) => (
                  <div
                    key={file.name}
                    data-hero
                    data-index={index}
                    className="relative bg-white"
                  >
                    <img
                      src={srcOf(file.name)}
                      alt={`详情页 ${index + 1}`}
                      className="block w-full cursor-zoom-in"
                      onClick={() => setViewer(index)}
                    />
                    {index === 0 && (
                      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/25 to-transparent" />
                    )}
                  </div>
                ))}
              </div>

              {/* 评价晒图分隔 */}
              <div className="flex items-center gap-3 bg-black px-4 py-4">
                <span className="h-px flex-1 bg-white/20" />
                <span className="text-[11px] tracking-wide text-white/80">以下为商品图及真实用户评价晒图</span>
                <span className="h-px flex-1 bg-white/20" />
              </div>

              {/* 晒图网格 */}
              <div
                className="grid gap-1 bg-black p-1"
                style={{ gridTemplateColumns: "repeat(auto-fit, minmax(118px, 1fr))" }}
              >
                {gallery.slice(0, 4).map((file, index) => (
                  <button
                    key={`${file.name}-${index}`}
                    className="relative overflow-hidden rounded-[6px] bg-[#111]"
                    type="button"
                    onClick={() => setViewer((index % gallery.length) + 1)}
                  >
                    <img
                      src={srcOf(file.name)}
                      alt={`晒图 ${index + 1}`}
                      className="h-[192px] w-full object-contain"
                    />
                    <span className="absolute bottom-1.5 left-1.5 rounded bg-black/45 px-1.5 py-0.5 text-[10px] text-white">
                      买家秀 {index + 1}
                    </span>
                  </button>
                ))}
              </div>

              {/* 颜色规格 */}
              <div className="bg-white px-4 py-4">
                <div className="flex items-center justify-between">
                  <p className="text-[12px] text-muted">
                    已选：<span className="text-ink">{selectedColor}</span> · 1 件
                  </p>
                  <button
                    className="text-[11px] text-muted underline-offset-2 hover:underline"
                    type="button"
                    onClick={() => setDrawer("cart")}
                  >
                    购物袋 {cartQty > 0 ? `(${cartQty})` : ""}
                  </button>
                </div>
                <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
                  {colors.map((color, index) => {
                    const file = images.find((item) => item.name === color.image) ?? images[index % images.length];
                    const selected = index === Math.min(colorIndex, colors.length - 1);
                    return (
                      <button
                        key={`${color.name}-${index}`}
                        type="button"
                        onClick={() => {
                          setColorIndex(index);
                          const target = images.findIndex((item) => item.name === file.name);
                          const node = scrollRef.current?.querySelector<HTMLElement>(
                            `[data-index="${Math.max(target, 0)}"]`,
                          );
                          node?.scrollIntoView({ behavior: "smooth", block: "start" });
                          setToast(`已切换到 ${color.name}`);
                        }}
                        className={`flex w-[86px] shrink-0 flex-col items-center gap-1 rounded-[8px] border p-1.5 transition ${
                          selected ? "border-[#f05a28] bg-[#fff5f0]" : "border-line bg-white"
                        }`}
                      >
                        <img
                          src={srcOf(file.name)}
                          alt={color.name}
                          className="h-14 w-full rounded-[5px] object-cover"
                        />
                        <span className="w-full truncate text-center text-[10px] text-ink">{color.name}</span>
                      </button>
                    );
                  })}
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(active.tags.length ? active.tags : ["正品保障", "7 天无理由", "48 小时发货"]).map((tag) => (
                    <span className="rounded-[3px] bg-[#fff1ea] px-1.5 py-0.5 text-[10px] text-[#c2410c]" key={tag}>
                      {tag}
                    </span>
                  ))}
                </div>
              </div>

              {/* 商品信息 */}
              <div className="mt-2 bg-white px-4 py-4">
                <p className="text-[11px] text-muted">{active.brand || "AI 生成品牌"}</p>
                <h2 className="mt-1 text-[15px] font-medium leading-6 text-ink">{active.title}</h2>
                <div className="mt-2 flex items-baseline gap-2">
                  <span className="text-[12px] text-[#f05a28]">平台补贴后</span>
                  <span className="font-display text-[26px] leading-none text-[#f05a28]">
                    {yuan(active.price)}
                  </span>
                  {active.original_price ? (
                    <span className="text-[11px] text-muted line-through">{yuan(active.original_price)}</span>
                  ) : null}
                </div>
                <p className="mt-1.5 text-[11px] text-muted">
                  已售 {active.sold.toLocaleString("zh-CN")} 件 · 库存 {active.stock} 件 · 48 小时内发货
                </p>
              </div>

              {/* 底部购买条 */}
              <div className="sticky bottom-0 z-20 bg-[#171513] px-3 pb-3 pt-2.5 text-white shadow-[0_-10px_30px_-18px_rgba(0,0,0,0.8)]">
                <div className="flex items-center gap-2">
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      className="flex w-8 flex-col items-center text-[9px] text-white/60"
                      type="button"
                      onClick={toggleLike}
                    >
                      <span className={`text-[16px] leading-none ${liked ? "text-[#f05a28]" : "text-white/85"}`}>
                        {liked ? "♥" : "♡"}
                      </span>
                      收藏
                    </button>
                    <button
                      className="flex w-8 flex-col items-center text-[9px] text-white/60"
                      type="button"
                      onClick={() => setDrawer("cart")}
                    >
                      <span className="relative text-[15px] leading-none text-white/85">
                        🛍
                        {cartQty > 0 && (
                          <span className="absolute -right-2 -top-1 rounded-full bg-[#f05a28] px-1 text-[8px] text-white">
                            {cartQty}
                          </span>
                        )}
                      </span>
                      购物袋
                    </button>
                  </div>
                  <div className="min-w-0 shrink-0 pr-1">
                    <p className="whitespace-nowrap text-[9px] leading-3 text-white/55">平台补贴后</p>
                    <p className="whitespace-nowrap font-display text-[17px] leading-5 text-white">
                      {priceText}
                      <span className="ml-0.5 text-[9px] font-normal text-white/55">起</span>
                    </p>
                  </div>
                  <div className="ml-auto flex min-w-0 flex-1 items-stretch gap-1.5">
                    <button
                      className="min-w-0 flex-1 rounded-full bg-[#ffb400] px-2 py-2.5 text-[12px] font-medium text-[#3a2500] active:scale-[0.99]"
                      type="button"
                      onClick={addCart}
                    >
                      加入购物车
                    </button>
                    <button
                      className="min-w-0 flex-1 rounded-full bg-[#f05a28] px-2 py-2.5 text-[12px] font-medium text-white active:scale-[0.99]"
                      type="button"
                      onClick={buyNow}
                    >
                      领券购买
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <p className="mt-3 text-center text-[11px] text-muted">
            手机尺寸预览 · 点击任意图片可全屏查看，左右方向键切换
          </p>
        </section>

        {/* 桌面端上架设置 */}
        <aside className="hidden w-[330px] shrink-0 xl:block">
          <ListingPanel
            jobId={jobId}
            draft={draft}
            images={allImages}
            saving={saving}
            onChange={setDraft}
            onSave={() => void saveListing()}
          />
        </aside>
      </main>

      {/* 全屏看图 */}
      {viewer !== null && (
        <div className="fixed inset-0 z-50 flex flex-col bg-black/95">
          <div className="flex items-center justify-between px-4 py-3 text-white">
            <button className="text-sm text-white/80" type="button" onClick={() => setViewer(null)}>
              关闭
            </button>
            <span className="text-[12px] tabular-nums text-white/70">
              {viewer + 1} / {images.length}
            </span>
            <a
              className="text-sm text-white/80"
              href={srcOf(images[viewer].name)}
              download={`详情页-${viewer + 1}.png`}
            >
              下载
            </a>
          </div>
          <div className="relative flex flex-1 items-center justify-center overflow-hidden px-4">
            <button
              className="absolute left-4 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white disabled:opacity-30"
              type="button"
              disabled={viewer === 0}
              onClick={() => setViewer((index) => Math.max((index ?? 0) - 1, 0))}
            >
              ‹
            </button>
            <img
              src={srcOf(images[viewer].name)}
              alt={`详情页 ${viewer + 1}`}
              className="max-h-full max-w-full object-contain"
            />
            <button
              className="absolute right-4 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white disabled:opacity-30"
              type="button"
              disabled={viewer === images.length - 1}
              onClick={() =>
                setViewer((index) => Math.min((index ?? 0) + 1, images.length - 1))
              }
            >
              ›
            </button>
          </div>
          <div className="flex justify-center gap-2 px-4 pb-5">
            {images.map((file, index) => (
              <button
                key={file.name}
                type="button"
                onClick={() => setViewer(index)}
                className={`h-1.5 rounded-full transition-all ${
                  index === viewer ? "w-6 bg-white" : "w-1.5 bg-white/35"
                }`}
                aria-label={`第 ${index + 1} 张`}
              />
            ))}
          </div>
        </div>
      )}

      {/* 选规格 / 购物袋 / 结算 */}
      {drawer === "sku" && (
        <Sheet title="选择规格" onClose={() => setDrawer("none")}>
          <div className="flex gap-3">
            <img
              src={srcOf(activeColor?.image && images.some((f) => f.name === activeColor.image) ? activeColor.image : hero.name)}
              alt="商品"
              className="h-24 w-24 rounded-lg object-cover"
            />
            <div className="min-w-0 flex-1">
              <p className="mt-1 font-display text-[22px] text-[#f05a28]">{priceText}</p>
              <p className="mt-1 text-[11px] text-muted">库存 {active.stock} 件</p>
              <p className="mt-2 text-[12px] text-ink">已选：{selectedColor}</p>
            </div>
          </div>
          <div className="mt-4 border-t border-line pt-4">
            <p className="text-[12px] font-medium text-ink">颜色</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {colors.map((color, index) => (
                <button
                  key={`${color.name}-${index}`}
                  type="button"
                  onClick={() => setColorIndex(index)}
                  className={`rounded-full border px-3 py-1.5 text-[11.5px] transition ${
                    index === Math.min(colorIndex, colors.length - 1)
                      ? "border-[#f05a28] bg-[#fff3ed] text-[#c2410c]"
                      : "border-line bg-white text-ink"
                  }`}
                >
                  {color.name}
                </button>
              ))}
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between border-t border-line pt-4">
            <span className="text-[12px] text-muted">数量</span>
            <Qty value={qty} onChange={setQty} />
          </div>
          <button
            className="mt-5 w-full rounded-full bg-[#f05a28] py-3 text-sm font-medium text-white"
            type="button"
            onClick={confirmSku}
          >
            {skuIntent === "buy" ? "确定，去结算" : "确定加入购物袋"}
          </button>
        </Sheet>
      )}

      {drawer === "cart" && (
        <Sheet title="购物袋" onClose={() => setDrawer("none")}>
          {cartQty === 0 ? (
            <p className="py-10 text-center text-sm text-muted">购物袋还是空的。</p>
          ) : (
            <>
              <div className="flex gap-3">
                <img src={srcOf(hero.name)} alt="商品" className="h-20 w-20 rounded-lg object-cover" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium">{active.title}</p>
                  <p className="mt-1 text-[11px] text-muted">{selectedColor}</p>
                  <p className="mt-2 text-[15px] text-[#f05a28]">{yuan(active.price)}</p>
                </div>
                <Qty value={qty} onChange={setQty} />
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-line pt-4 text-sm">
                <span className="text-muted">合计（{cartQty} 件）</span>
                <strong className="font-display text-[22px] text-[#f05a28]">
                  {yuan(active.price * cartQty)}
                </strong>
              </div>
              <button
                className="mt-4 w-full rounded-full bg-[#f05a28] py-3 text-sm font-medium text-white"
                type="button"
                onClick={() => setDrawer("checkout")}
              >
                去结算
              </button>
            </>
          )}
        </Sheet>
      )}

      {drawer === "checkout" && (
        <Sheet title="确认订单" onClose={() => setDrawer("none")}>
          {orderNo ? (
            <div className="py-8 text-center">
              <p className="text-[34px]">✓</p>
              <p className="mt-2 font-display text-[20px] text-ink">下单成功</p>
              <p className="mt-1 text-[12px] text-muted">订单号 {orderNo}（演示流程，未真实扣款）</p>
              <button
                className="mt-6 rounded-full bg-ink px-6 py-2.5 text-sm text-canvas"
                type="button"
                onClick={() => {
                  setDrawer("none");
                  setOrderNo("");
                  setCartQty(0);
                }}
              >
                继续浏览
              </button>
            </div>
          ) : (
            <>
              <div className="rounded-[10px] bg-canvas p-3 text-[12px] leading-6 text-muted">
                收货人：李女士 · 138****6688
                <br />
                陕西省汉中市汉台区 · 东关街道示例地址
              </div>
              <div className="mt-4 flex gap-3">
                <img src={srcOf(hero.name)} alt="商品" className="h-20 w-20 rounded-lg object-cover" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium">{active.title}</p>
                  <p className="mt-1 text-[11px] text-muted">{selectedColor}</p>
                  <div className="mt-2 flex items-center justify-between">
                    <span className="text-[14px] text-[#f05a28]">{yuan(active.price)}</span>
                    <Qty value={qty} onChange={setQty} />
                  </div>
                </div>
              </div>
              <div className="mt-4 space-y-2 border-t border-line pt-4 text-[12px] text-muted">
                <p className="flex justify-between">
                  <span>商品金额</span>
                  <span>{yuan(subtotal)}</span>
                </p>
                <p className="flex justify-between">
                  <span>运费</span>
                  <span>包邮</span>
                </p>
                <p className="flex justify-between">
                  <span>优惠券</span>
                  <span className="text-[#f05a28]">-{yuan(Math.min(20, subtotal * 0.1))}</span>
                </p>
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-sm text-muted">应付</span>
                <strong className="font-display text-[24px] text-[#f05a28]">
                  {yuan(Math.max(subtotal - Math.min(20, subtotal * 0.1), 0))}
                </strong>
              </div>
              <button
                className="mt-4 w-full rounded-full bg-[#f05a28] py-3 text-sm font-medium text-white"
                type="button"
                onClick={() => {
                  setOrderNo(`TY${Date.now().toString().slice(-10)}`);
                  setToast("下单成功（演示）");
                }}
              >
                提交订单
              </button>
            </>
          )}
        </Sheet>
      )}

      {drawer === "settings" && (
        <Sheet title="上架设置" onClose={() => setDrawer("none")}>
          <ListingPanel
            jobId={jobId}
            draft={draft}
            images={allImages}
            saving={saving}
            onChange={setDraft}
            onSave={() => void saveListing()}
          />
        </Sheet>
      )}

      {toast && (
        <div className="fixed bottom-8 left-1/2 z-[60] -translate-x-1/2 rounded-full bg-ink px-5 py-2.5 text-[12.5px] text-canvas shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}

function Qty({ value, onChange }: { value: number; onChange: (value: number) => void }) {
  return (
    <div className="flex items-center overflow-hidden rounded-full border border-line">
      <button
        className="px-2.5 py-1 text-sm text-muted disabled:opacity-35"
        type="button"
        disabled={value <= 1}
        onClick={() => onChange(Math.max(1, value - 1))}
      >
        −
      </button>
      <span className="min-w-6 text-center text-[12px] tabular-nums">{value}</span>
      <button
        className="px-2.5 py-1 text-sm text-muted"
        type="button"
        onClick={() => onChange(Math.min(99, value + 1))}
      >
        +
      </button>
    </div>
  );
}

function Sheet({
  title,
  children,
  onClose,
}: {
  title: string;
  children: React.ReactNode;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/45 px-0 sm:items-center sm:px-4">
      <div className="max-h-[86vh] w-full overflow-y-auto rounded-t-[20px] bg-surface p-5 sm:max-w-md sm:rounded-[20px]">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="font-display text-[17px] font-semibold text-ink">{title}</h3>
          <button className="text-sm text-muted" type="button" onClick={onClose}>
            关闭
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

function ListingPanel({
  jobId,
  draft,
  images,
  saving,
  onChange,
  onSave,
}: {
  jobId: number;
  draft: Listing | null;
  images: FileItem[];
  saving: boolean;
  onChange: (value: Listing) => void;
  onSave: () => void;
}) {
  if (!draft) return null;

  const update = (patch: Partial<Listing>) => onChange({ ...draft, ...patch });

  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <h2 className="card-title">上架设置</h2>
        <span className="text-[11px] text-muted">保存在这条任务里</span>
      </div>
      <p className="mt-1 text-[11.5px] leading-5 text-muted">
        价格、标题、颜色只影响这个预览页，不会改动 AI 生成的图片。
      </p>

      <label className="mt-4 block text-[12px] font-medium text-ink">
        商品标题
        <input
          className="input"
          value={draft.title}
          onChange={(event) => update({ title: event.target.value })}
        />
      </label>

      <div className="mt-3 grid grid-cols-2 gap-3">
        <label className="block text-[12px] font-medium text-ink">
          售价（元）
          <input
            className="input"
            inputMode="decimal"
            value={draft.price}
            onChange={(event) => update({ price: Math.max(0, Number(event.target.value) || 0) })}
          />
        </label>
        <label className="block text-[12px] font-medium text-ink">
          划线价（元）
          <input
            className="input"
            inputMode="decimal"
            value={draft.original_price ?? ""}
            onChange={(event) =>
              update({ original_price: event.target.value ? Number(event.target.value) : null })
            }
          />
        </label>
        <label className="block text-[12px] font-medium text-ink">
          库存
          <input
            className="input"
            inputMode="numeric"
            value={draft.stock}
            onChange={(event) => update({ stock: Math.max(0, Number(event.target.value) || 0) })}
          />
        </label>
        <label className="block text-[12px] font-medium text-ink">
          已售
          <input
            className="input"
            inputMode="numeric"
            value={draft.sold}
            onChange={(event) => update({ sold: Math.max(0, Number(event.target.value) || 0) })}
          />
        </label>
      </div>

      <label className="mt-3 block text-[12px] font-medium text-ink">
        品牌 / 店铺
        <input
          className="input"
          value={draft.brand}
          onChange={(event) => update({ brand: event.target.value })}
        />
      </label>

      <div className="mt-4">
        <p className="text-[12px] font-medium text-ink">展示图</p>
        <p className="mt-1 text-[11px] leading-5 text-muted">
          取消勾选即可隐藏失败占位图，至少保留一张。
        </p>
        <div className="mt-2 grid grid-cols-5 gap-1.5">
          {images.map((file) => {
            const visible = !draft.hidden_images.includes(file.name);
            return (
              <button
                key={file.name}
                type="button"
                onClick={() => {
                  const next = visible
                    ? draft.hidden_images.filter((name) => name !== file.name)
                    : [...draft.hidden_images, file.name];
                  if (next.length >= images.length) return;
                  update({ hidden_images: next });
                }}
                className={`relative overflow-hidden rounded-md border transition ${
                  visible ? "border-brand" : "border-line opacity-45"
                }`}
                title={visible ? "当前展示，点击隐藏" : "已隐藏，点击恢复"}
              >
                <img
                  src={`/api/v1/ai-apps/jobs/${jobId}/files/${file.name}`}
                  alt={file.name}
                  className="h-12 w-full object-cover"
                />
                <span
                  className={`absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded-full text-[9px] ${
                    visible ? "bg-brand text-white" : "bg-white/80 text-muted"
                  }`}
                >
                  {visible ? "✓" : ""}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <div className="mt-4">
        <p className="text-[12px] font-medium text-ink">颜色规格</p>
        <div className="mt-2 space-y-2">
          {draft.colors.map((color, index) => (
            <div className="flex items-center gap-2" key={`${color.name}-${index}`}>
              <img
                src={`/api/v1/ai-apps/jobs/${jobId}/files/${color.image}`}
                alt={color.name}
                className="h-9 w-9 shrink-0 rounded-md border border-line object-cover"
              />
              <input
                className="input-sm flex-1"
                value={color.name}
                onChange={(event) => {
                  const colors = draft.colors.map((item, i) =>
                    i === index ? { ...item, name: event.target.value } : item,
                  );
                  update({ colors });
                }}
              />
              <select
                className="input-sm w-[64px]"
                value={color.image}
                onChange={(event) => {
                  const colors = draft.colors.map((item, i) =>
                    i === index ? { ...item, image: event.target.value } : item,
                  );
                  update({ colors });
                }}
              >
                {images.map((file, fileIndex) => (
                  <option key={file.name} value={file.name}>
                    图 {fileIndex + 1}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      <button
        className="btn-primary mt-5 w-full"
        type="button"
        disabled={saving}
        onClick={onSave}
      >
        {saving ? "保存中…" : "保存并同步预览"}
      </button>
    </div>
  );
}

function buildDefaultListing(job: Job): Listing {
  const values = job.input_data?.values ?? {};
  const brief = String(values.brief ?? "").split("\n")[0].replace(/^帮我设计一个/, "").replace(/[【】]/g, "");
  const images = (job.result?.files ?? []).filter((file) => file.kind === "image");
  const names = ["经典款", "雾蓝", "暖砂"];
  return {
    title: brief.slice(0, 40) || "AI 生成商品详情页",
    brand: "图语 · AI 严选",
    price: 299,
    original_price: 399,
    stock: 999,
    sold: 1284,
    colors: images.slice(0, 3).map((file, index) => ({
      name: names[index] ?? `配色 ${index + 1}`,
      image: file.name,
    })),
    tags: ["正品保障", "7 天无理由", "48 小时发货"],
    hidden_images: [],
  };
}

function mergeListing(fallback: Listing, saved: Partial<Listing>): Listing {
  return {
    ...fallback,
    ...saved,
    colors: Array.isArray(saved.colors) && saved.colors.length ? saved.colors : fallback.colors,
    tags: Array.isArray(saved.tags) && saved.tags.length ? saved.tags : fallback.tags,
    hidden_images: Array.isArray(saved.hidden_images) ? saved.hidden_images : [],
  };
}
