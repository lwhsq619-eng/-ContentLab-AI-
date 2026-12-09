"use client";

import { useCallback, useEffect, useState } from "react";

import { apiRequest as api } from "@/lib/http";

type Asset = {
  name: string;
  kind: "image" | "video" | "audio";
  url: string;
  size: number;
  updated_at: string;
};

const KIND_LABEL: Record<string, string> = { image: "图片", video: "视频", audio: "音频" };
const FILTERS = [
  { id: "all", label: "全部" },
  { id: "image", label: "图片" },
  { id: "video", label: "视频" },
  { id: "audio", label: "音频" },
];

const UPLOAD_TARGETS: Record<string, { url: string; accept: string; label: string }> = {
  image: { url: "/api/v1/uploads/images", accept: "image/jpeg,image/png,image/webp", label: "上传图片" },
  video: { url: "/api/v1/uploads/videos", accept: "video/mp4,video/quicktime,video/webm", label: "上传视频" },
  audio: { url: "/api/v1/uploads/sources", accept: "audio/mpeg,audio/wav,audio/x-wav,audio/mp4,audio/ogg", label: "上传音频" },
};

function size(bytes: number) {
  if (bytes > 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  if (bytes > 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

function when(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

export function AssetLibrary() {
  const [items, setItems] = useState<Asset[]>([]);
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const refresh = useCallback(async () => {
    try {
      setItems((await api<{ items: Asset[] }>("/api/v1/assets")).items);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "素材库加载失败。");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function upload(event: React.ChangeEvent<HTMLInputElement>, kind: string) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length) return;
    const target = UPLOAD_TARGETS[kind];
    setBusy("upload");
    setError("");
    setMessage("");
    try {
      for (const file of files) {
        const form = new FormData();
        form.set("file", file);
        await api(target.url, { method: "POST", body: form });
      }
      setMessage(`已上传 ${files.length} 个文件。`);
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "上传失败。");
    } finally {
      setBusy("");
    }
  }

  async function remove(asset: Asset) {
    if (!window.confirm(`删除「${asset.name}」？引用它的商品和详情页会显示缺图。`)) return;
    setBusy(asset.name);
    setError("");
    try {
      await api("/api/v1/assets/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: asset.name }),
      });
      await refresh();
      setMessage("已删除。");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "删除失败。");
    } finally {
      setBusy("");
    }
  }

  async function copy(asset: Asset) {
    try {
      await navigator.clipboard.writeText(asset.url);
      setMessage(`已复制引用地址：${asset.url}`);
    } catch {
      setError(`复制失败，手动复制这个地址：${asset.url}`);
    }
  }

  const visible = filter === "all" ? items : items.filter((item) => item.kind === filter);
  const counts = {
    image: items.filter((item) => item.kind === "image").length,
    video: items.filter((item) => item.kind === "video").length,
    audio: items.filter((item) => item.kind === "audio").length,
  };

  return (
    <div>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">商品资产</p>
          <h1 className="page-title">素材库</h1>
          <p className="page-sub">
            这个账号上传过的图片、视频和音频都汇总在这里。同一张图可以直接复制引用地址，贴到商品库或详情页里复用。
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {Object.entries(UPLOAD_TARGETS).map(([kind, target]) => (
            <label key={kind} className="btn-ghost cursor-pointer">
              {busy === "upload" ? "上传中…" : target.label}
              <input
                accept={target.accept}
                className="hidden"
                disabled={busy === "upload"}
                multiple={kind === "image"}
                onChange={(event) => void upload(event, kind)}
                type="file"
              />
            </label>
          ))}
        </div>
      </header>

      {error && <p className="notice-error mt-5">{error}</p>}
      {message && <p className="notice-success mt-5">{message}</p>}

      <div className="mt-6 flex flex-wrap items-center gap-2">
        {FILTERS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setFilter(item.id)}
            className={`rounded-full border px-3 py-1.5 text-xs transition ${
              filter === item.id
                ? "border-ink bg-ink text-canvas"
                : "border-line-strong bg-surface text-muted hover:border-brass/60"
            }`}
          >
            {item.label}
            <span className="ml-1.5 tabular-nums opacity-70">
              {item.id === "all" ? items.length : counts[item.id as keyof typeof counts]}
            </span>
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <div className="mt-6 rounded-[16px] border border-dashed border-line-strong bg-surface/60 px-6 py-14 text-center">
          <p className="font-display text-[20px] text-ink">这里还没有素材</p>
          <p className="mx-auto mt-2 max-w-md text-[13px] leading-6 text-muted">
            从右上角上传图片、视频或音频，或在商品详情页工作台上传商品图后，文件会自动出现在这里。
          </p>
        </div>
      ) : (
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {visible.map((asset) => (
            <article className="card overflow-hidden" key={asset.name}>
              <div className="flex h-[150px] items-center justify-center overflow-hidden bg-canvas/60">
                {asset.kind === "image" ? (
                  <img src={asset.url} alt={asset.name} className="h-full w-full object-cover" />
                ) : asset.kind === "video" ? (
                  <video className="h-full w-full object-cover" controls preload="metadata" src={asset.url} />
                ) : (
                  <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-brand-soft/70 px-4">
                    <span className="flex h-9 w-9 items-center justify-center rounded-full border border-brand/25 text-[13px] text-brand">
                      ♪
                    </span>
                    <audio className="w-full" controls preload="metadata" src={asset.url} />
                  </div>
                )}
              </div>
              <div className="p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="chip-outline">{KIND_LABEL[asset.kind]}</span>
                  <span className="text-[11px] tabular-nums text-muted">{size(asset.size)}</span>
                </div>
                <p className="mt-2 truncate text-[12px] text-ink" title={asset.name}>
                  {asset.name}
                </p>
                <p className="mt-0.5 text-[11px] text-muted">{when(asset.updated_at)}</p>
                <div className="mt-2.5 flex gap-2">
                  <button type="button" className="btn-ghost btn-sm flex-1" onClick={() => void copy(asset)}>
                    复制引用
                  </button>
                  <button
                    type="button"
                    className="btn-ghost btn-sm text-muted"
                    disabled={busy === asset.name}
                    onClick={() => void remove(asset)}
                  >
                    删除
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
