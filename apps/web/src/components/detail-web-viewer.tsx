"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { apiRequest } from "@/lib/http";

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

type FileItem = { name: string; kind: string };

type Job = {
  id: number;
  status: string;
  created_at: string;
  input_data: { app_id?: string; values?: Record<string, string>; listing?: Listing } | null;
  result: { files?: FileItem[] } | null;
};

const CHAPTERS = [
  "产品主视觉",
  "核心卖点",
  "细节展示",
  "使用场景",
  "规格说明",
  "更多细节",
  "产品故事",
];

function buildListing(job: Job | null): Listing {
  const saved = (job?.input_data?.listing ?? {}) as Partial<Listing>;
  const files = (job?.result?.files ?? []).filter((file) => file.kind === "image");
  // 旧版长图工作流会多出一张超长拼接总览图，默认只翻前 5 张；
  // 新版主图工作流先给 1 张 6 图拼贴总览，再给 6 张单图，默认隐藏总览、只翻 6 张主图。
  const legacyLongSheet = job?.input_data?.app_id === "detail-sheet";
  const gridSheet = job?.input_data?.app_id === "product-grid";
  const fallbackHidden = legacyLongSheet && files.length > 5
    ? [files[files.length - 1].name]
    : gridSheet && files.length > 6
      ? [files[0].name]
      : [];
  return {
    title: "产品图册",
    brand: "图语严选",
    price: 0,
    original_price: null,
    stock: 0,
    sold: 0,
    colors: [],
    tags: ["产品图册", "整页设计", "可直接分享"],
    ...saved,
    hidden_images: saved.hidden_images?.length ? saved.hidden_images : fallbackHidden,
  };
}

function chapterOf(index: number) {
  return CHAPTERS[Math.min(index, CHAPTERS.length - 1)];
}

export function DetailWebViewer({ embedded = false }: { embedded?: boolean }) {
  const params = useParams<{ jobId: string }>();
  const jobId = Number(params?.jobId);

  const [job, setJob] = useState<Job | null>(null);
  const [listing, setListing] = useState<Listing | null>(null);
  const [settings, setSettings] = useState<Listing | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [active, setActive] = useState(0);
  const [frameRatio, setFrameRatio] = useState(9 / 16);
  const ratios = useRef<Record<string, number>>({});
  const [toast, setToast] = useState("");
  const dragStart = useRef<number | null>(null);

  useEffect(() => {
    if (!Number.isFinite(jobId) || jobId <= 0) {
      setError("任务编号不正确。");
      setLoading(false);
      return;
    }
    apiRequest<{ item: Job }>(`/api/v1/ai-apps/jobs/${jobId}`)
      .then(({ item }) => {
        setJob(item);
        const next = buildListing(item);
        setListing(next);
        setSettings(next);
      })
      .catch((caught) => setError(caught instanceof Error ? caught.message : "图册加载失败。"))
      .finally(() => setLoading(false));
  }, [jobId]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 2200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const allImages = useMemo(
    () => (job?.result?.files ?? []).filter((file) => file.kind === "image"),
    [job],
  );
  const images = useMemo(() => {
    const hidden = listing?.hidden_images ?? [];
    const visible = allImages.filter((file) => !hidden.includes(file.name));
    return visible.length ? visible : allImages;
  }, [allImages, listing?.hidden_images]);

  const current = listing ?? buildListing(job);
  const total = images.length;
  const safeActive = Math.min(active, Math.max(total - 1, 0));

  useEffect(() => {
    const name = images[safeActive]?.name;
    const ratio = name ? ratios.current[name] : 0;
    if (ratio > 0) setFrameRatio(ratio);
  }, [safeActive, images]);
  const srcOf = useCallback(
    (name: string) => `/api/v1/ai-apps/jobs/${jobId}/files/${name}`,
    [jobId],
  );

  useEffect(() => {
    if (active > Math.max(total - 1, 0)) setActive(Math.max(total - 1, 0));
  }, [active, total]);

  const go = useCallback(
    (delta: number) => {
      if (total <= 1) return;
      setActive((index) => (index + delta + total) % total);
    },
    [total],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSettingsOpen(false);
      }
      if (event.key === "ArrowRight") go(1);
      if (event.key === "ArrowLeft") go(-1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  function onPointerDown(event: React.PointerEvent<HTMLDivElement>) {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    dragStart.current = event.clientX;
  }

  function onPointerUp(event: React.PointerEvent<HTMLDivElement>) {
    if (dragStart.current === null) return;
    const diff = event.clientX - dragStart.current;
    dragStart.current = null;
    if (Math.abs(diff) > 42) go(diff < 0 ? 1 : -1);
  }

  async function saveSettings() {
    if (!settings) return;
    if (!settings.title.trim()) {
      setToast("图册标题不能为空。");
      return;
    }
    setSaving(true);
    try {
      const { item } = await apiRequest<{ item: Job }>(`/api/v1/ai-apps/jobs/${jobId}/listing`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...current,
          title: settings.title.trim(),
          brand: settings.brand.trim(),
          hidden_images: settings.hidden_images,
        }),
      });
      setJob(item);
      const saved = buildListing(item);
      setListing(saved);
      setSettings(saved);
      setActive(0);
      setSettingsOpen(false);
      setToast("图册信息已保存。");
    } catch (caught) {
      setToast(caught instanceof Error ? caught.message : "保存失败。");
    } finally {
      setSaving(false);
    }
  }

  async function downloadAll() {
    if (!images.length) return;
    setToast("开始下载整册图片…");
    for (const [index, file] of images.entries()) {
      try {
        const response = await fetch(srcOf(file.name));
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `${current.title}-${String(index + 1).padStart(2, "0")}.png`;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
        await new Promise((resolve) => window.setTimeout(resolve, 220));
      } catch {
        setToast(`第 ${index + 1} 张下载失败，可右键另存。`);
        return;
      }
    }
    setToast("整册图片已开始下载。");
  }

  async function share() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setToast("图册链接已复制。");
    } catch {
      setToast(window.location.href);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0d0c0b] text-sm text-canvas/60">
        正在加载产品图册…
      </div>
    );
  }

  if (error || !listing) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-[#0d0c0b] px-6 text-center text-canvas">
        <p className="font-display text-2xl">图册打不开</p>
        <p className="text-sm text-canvas/55">{error || "没有找到这条成片。"}</p>
        <Link className="rounded-full border border-white/20 px-4 py-2 text-sm text-canvas" href="/apps">
          返回 AI 应用
        </Link>
      </div>
    );
  }

  const stage = (
    <div className="flex min-h-0 flex-1 flex-col">
      <div
        className={`relative mx-auto overflow-hidden rounded-[20px] border border-white/10 bg-[#141210] ${
          embedded
            ? "h-[620px] w-auto max-h-[calc(100vh-260px)]"
            : "w-full max-h-[calc(100vh-190px)] lg:h-[calc(100vh-190px)] lg:w-auto"
        }`}
        onPointerDown={onPointerDown}
        onPointerUp={onPointerUp}
        onPointerCancel={() => { dragStart.current = null; }}
        style={{ touchAction: "pan-y", aspectRatio: frameRatio }}
      >
        <div
          className="relative flex h-full transition-transform duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]"
          style={{ transform: `translateX(-${safeActive * 100}%)` }}
        >
          {images.map((file, index) => (
            <div key={file.name} className="relative h-full w-full shrink-0 overflow-hidden">
              <img
                src={srcOf(file.name)}
                alt={`${current.title} 第 ${index + 1} 张`}
                className="absolute inset-0 h-full w-full select-none object-cover"
                draggable={false}
                onLoad={(event) => {
                  const image = event.currentTarget;
                  const ratio = image.naturalWidth / image.naturalHeight;
                  if (!Number.isFinite(ratio) || ratio <= 0) return;
                  ratios.current[file.name] = ratio;
                  if (index === safeActive) setFrameRatio(ratio);
                }}
              />
            </div>
          ))}
        </div>

        <button
          className="absolute left-3 top-1/2 z-10 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full border border-white/15 bg-black/45 text-xl text-white/85 backdrop-blur transition hover:bg-black/70 disabled:opacity-20 sm:left-4 sm:h-11 sm:w-11"
          type="button"
          onClick={() => go(-1)}
          disabled={total <= 1}
          aria-label="上一张"
        >
          ‹
        </button>
        <button
          className="absolute right-3 top-1/2 z-10 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full border border-white/15 bg-black/45 text-xl text-white/85 backdrop-blur transition hover:bg-black/70 disabled:opacity-20 sm:right-4 sm:h-11 sm:w-11"
          type="button"
          onClick={() => go(1)}
          disabled={total <= 1}
          aria-label="下一张"
        >
          ›
        </button>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <div className="flex min-w-0 flex-1 gap-2 overflow-x-auto pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          {images.map((file, index) => (
            <button
              key={file.name}
              type="button"
              onClick={() => setActive(index)}
              className={`relative h-14 w-14 shrink-0 overflow-hidden rounded-[9px] border bg-[#181512] transition sm:h-16 sm:w-16 ${
                index === safeActive ? "border-brass ring-1 ring-brass/40" : "border-white/10 opacity-55 hover:opacity-90"
              }`}
            >
              <img src={srcOf(file.name)} alt={`缩略图 ${index + 1}`} className="h-full w-full object-cover" />
              <span className="absolute bottom-0.5 left-1 text-[8.5px] tabular-nums text-white/75">
                {String(index + 1).padStart(2, "0")}
              </span>
            </button>
          ))}
        </div>
        <p className="hidden shrink-0 text-[10.5px] text-canvas/40 sm:block">左右滑动查看下一张</p>
      </div>
    </div>
  );

  return (
    <div
      className={`min-h-screen bg-[#0d0c0b] text-canvas ${
        embedded ? "" : "lg:flex lg:h-screen lg:flex-col lg:overflow-hidden"
      }`}
    >
      {!embedded && (
        <header className="shrink-0 border-b border-white/10 bg-[#0d0c0b]/90 backdrop-blur-xl">
          <div className="mx-auto flex h-14 max-w-[1080px] items-center gap-4 px-4 lg:px-8">
            <Link className="flex items-center gap-2.5" href="/apps">
              <span className="flex h-8 w-8 items-center justify-center rounded-[9px] bg-brass font-display text-base text-[#17130f]">
                图
              </span>
              <span className="font-display text-[16px] tracking-tight">图语严选</span>
              <span className="hidden rounded-full border border-white/15 px-2 py-0.5 text-[9.5px] text-canvas/50 sm:inline">
                产品图册
              </span>
            </Link>
            <div className="ml-auto flex items-center gap-1.5">
              <button
                className="rounded-full border border-white/15 px-3 py-1.5 text-[11px] text-canvas/75 transition hover:bg-white/10"
                type="button"
                onClick={share}
              >
                分享
              </button>
              <button
                className="hidden rounded-full border border-white/15 px-3 py-1.5 text-[11px] text-canvas/75 transition hover:bg-white/10 sm:block"
                type="button"
                onClick={downloadAll}
              >
                下载整册
              </button>
              <button
                className="rounded-full border border-white/15 px-3 py-1.5 text-[11px] text-canvas/75 transition hover:bg-white/10"
                type="button"
                onClick={() => {
                  setSettings({ ...current });
                  setSettingsOpen(true);
                }}
              >
                管理图册
              </button>
              <Link
                className="rounded-full bg-canvas px-3.5 py-1.5 text-[11px] text-ink transition hover:bg-white"
                href="/apps"
              >
                返回
              </Link>
            </div>
          </div>
        </header>
      )}

      <main
        className={
          embedded
            ? "mx-auto w-full max-w-[1200px] px-3 py-3 sm:px-4"
            : "mx-auto grid w-full max-w-[1080px] flex-1 grid-cols-1 gap-5 px-4 py-4 sm:px-6 lg:min-h-0 lg:grid-cols-[230px_minmax(0,1fr)] lg:gap-6 lg:px-8 lg:py-6"
        }
      >
        {embedded ? (
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-[9px] uppercase tracking-[0.26em] text-brass">AI Product Book</p>
              <h1 className="mt-1 font-display text-[22px] leading-tight">{current.title}</h1>
            </div>
            <div className="flex items-center gap-2 text-[10.5px] text-canvas/45">
              <span>{current.brand || "图语严选"}</span>
              <span>·</span>
              <span>{total} 张产品介绍图</span>
            </div>
          </div>
        ) : (
          <aside className="flex min-h-0 flex-col">
            <p className="text-[9px] uppercase tracking-[0.28em] text-brass">AI Product Book</p>
            <h1 className="mt-2 font-display text-[26px] leading-[1.2] tracking-tight lg:text-[30px]">
              {current.title}
            </h1>
            <p className="mt-2 text-[11px] text-canvas/45">
              {current.brand || "图语严选"} · {total} 张产品介绍图
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {current.tags.filter((tag) => tag.length <= 12).slice(0, 4).map((tag) => (
                <span key={tag} className="rounded-full border border-white/12 px-2 py-0.5 text-[9.5px] text-canvas/55">
                  {tag}
                </span>
              ))}
              {current.colors.slice(0, 3).map((color) => (
                <span key={color.name} className="rounded-full border border-brass/25 bg-brass/10 px-2 py-0.5 text-[9.5px] text-brass/90">
                  {color.name}
                </span>
              ))}
            </div>

            <div className="mt-6 hidden min-h-0 flex-1 flex-col lg:flex">
              <p className="text-[9px] uppercase tracking-[0.22em] text-canvas/30">Chapters</p>
              <div className="mt-2 space-y-0.5 overflow-y-auto">
                {images.map((file, index) => (
                  <button
                    key={file.name}
                    type="button"
                    onClick={() => setActive(index)}
                    className={`flex w-full items-center gap-3 border-l py-2.5 pl-3 text-left transition ${
                      index === safeActive
                        ? "border-brass text-canvas"
                        : "border-white/10 text-canvas/40 hover:border-white/30 hover:text-canvas/75"
                    }`}
                  >
                    <span className={`text-[9.5px] tabular-nums ${index === safeActive ? "text-brass" : ""}`}>
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <span className="text-[12px]">{chapterOf(index)}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-5 hidden border-t border-white/10 pt-4 text-[10px] leading-5 text-canvas/35 lg:block">
              <p>← → 键或左右滑动切换图片</p>
              <p>一张一张左右翻页，用图片完整介绍产品。</p>
            </div>
          </aside>
        )}

        <section className="flex min-h-0 flex-col">{stage}</section>
      </main>

      {settingsOpen && settings && (
        <div className="fixed inset-0 z-[95] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-[560px] rounded-[18px] border border-line bg-surface p-5 text-ink shadow-2xl">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div>
                <p className="text-[10px] uppercase tracking-[0.22em] text-brass">Album Settings</p>
                <h2 className="mt-1 font-display text-xl">管理图册</h2>
              </div>
              <button className="flex h-8 w-8 items-center justify-center rounded-full text-lg text-muted hover:bg-canvas" type="button" onClick={() => setSettingsOpen(false)} aria-label="关闭">
                ×
              </button>
            </div>
            <label className="mt-4 block">
              <span className="mb-1 block text-[11px] text-muted">图册标题</span>
              <input
                className="input w-full"
                value={settings.title}
                onChange={(event) => setSettings({ ...settings, title: event.target.value })}
              />
            </label>
            <label className="mt-3 block">
              <span className="mb-1 block text-[11px] text-muted">品牌 / 店铺</span>
              <input
                className="input w-full"
                value={settings.brand}
                onChange={(event) => setSettings({ ...settings, brand: event.target.value })}
              />
            </label>
            <div className="mt-4">
              <p className="text-[11px] text-muted">展示图片（取消勾选可隐藏失败图，至少保留一张）</p>
              <div className="mt-2 grid grid-cols-5 gap-2">
                {allImages.map((file) => {
                  const visible = !settings.hidden_images.includes(file.name);
                  return (
                    <button
                      key={file.name}
                      type="button"
                      onClick={() => {
                        const next = visible
                          ? settings.hidden_images.filter((name) => name !== file.name)
                          : [...settings.hidden_images, file.name];
                        if (next.length >= allImages.length) return;
                        setSettings({ ...settings, hidden_images: next });
                      }}
                      className={`relative overflow-hidden rounded-md border ${visible ? "border-brand" : "border-line opacity-40"}`}
                    >
                      <img src={srcOf(file.name)} alt={file.name} className="h-16 w-full object-cover" />
                      <span className={`absolute right-1 top-1 flex h-4 w-4 items-center justify-center rounded-full text-[9px] ${visible ? "bg-brand text-white" : "bg-white/80 text-muted"}`}>
                        {visible ? "✓" : ""}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="mt-5 flex gap-2">
              <button className="btn-ghost flex-1" type="button" onClick={() => setSettingsOpen(false)}>
                取消
              </button>
              <button className="btn-primary flex-1 disabled:opacity-50" type="button" onClick={() => void saveSettings()} disabled={saving}>
                {saving ? "保存中…" : "保存图册"}
              </button>
            </div>
          </div>
        </div>
      )}

      {toast && (
        <div className="fixed bottom-6 left-1/2 z-[100] -translate-x-1/2 rounded-full bg-canvas px-5 py-2.5 text-[12px] text-ink shadow-xl">
          {toast}
        </div>
      )}
    </div>
  );
}
