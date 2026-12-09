"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { apiRequest as api } from "@/lib/http";
import { themeLabel } from "@/lib/i18n";

type Product = {
  id: number;
  name: string;
  price: string;
  brand: string;
  category: string;
  selling_points: string[];
  specifications: string;
  notes: string;
  theme: string;
  image_paths: string[];
  status: string;
  created_at: string;
};

type Draft = {
  name: string;
  price: string;
  brand: string;
  category: string;
  points: string;
  specifications: string;
  theme: string;
  image_paths: string[];
};

const EMPTY: Draft = {
  name: "",
  price: "",
  brand: "",
  category: "",
  points: "",
  specifications: "",
  theme: "linen",
  image_paths: [],
};

const THEME_CHOICES = [
  { id: "linen", label: "亚麻米" },
  { id: "journal", label: "杂志白" },
  { id: "aplus", label: "深色 A+" },
  { id: "sage", label: "鼠尾草" },
  { id: "amber", label: "琥珀" },
  { id: "midnight", label: "午夜蓝" },
];

function cover(paths: string[]) {
  const name = paths[0]?.split("/").pop();
  return name ? `/api/v1/uploads/images/${name}` : "";
}

export function CatalogWorkspace() {
  const [products, setProducts] = useState<Product[]>([]);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const refresh = useCallback(async () => {
    try {
      setProducts((await api<{ items: Product[] }>("/api/v1/products")).items);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "商品库加载失败。");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function uploadCover(event: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length) return;
    setBusy("upload");
    setError("");
    try {
      const paths: string[] = [];
      for (const file of files.slice(0, 9 - draft.image_paths.length)) {
        const form = new FormData();
        form.set("file", file);
        const result = await api<{ path: string }>("/api/v1/uploads/images", { method: "POST", body: form });
        paths.push(result.path);
      }
      setDraft((current) => ({ ...current, image_paths: [...current.image_paths, ...paths].slice(0, 9) }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "图片上传失败。");
    } finally {
      setBusy("");
    }
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    if (!draft.name.trim()) {
      setError("商品名称必填。");
      return;
    }
    setBusy("save");
    setError("");
    setMessage("");
    const body = {
      name: draft.name,
      price: draft.price,
      brand: draft.brand,
      category: draft.category,
      selling_points: draft.points.split("\n").map((item) => item.trim()).filter(Boolean),
      specifications: draft.specifications,
      theme: draft.theme,
      image_paths: draft.image_paths,
    };
    try {
      if (editingId) {
        await api(`/api/v1/products/${editingId}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        setMessage(`已更新「${draft.name}」。`);
      } else {
        await api("/api/v1/products", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        setMessage(`已新建「${draft.name}」，可以直接去生成详情页。`);
      }
      setDraft(EMPTY);
      setEditingId(null);
      setOpen(false);
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "保存失败。");
    } finally {
      setBusy("");
    }
  }

  function edit(product: Product) {
    setEditingId(product.id);
    setDraft({
      name: product.name,
      price: product.price,
      brand: product.brand,
      category: product.category,
      points: (product.selling_points ?? []).join("\n"),
      specifications: product.specifications,
      theme: product.theme || "linen",
      image_paths: product.image_paths ?? [],
    });
    setOpen(true);
    setMessage("");
    setError("");
  }

  async function archive(product: Product) {
    if (!window.confirm(`把「${product.name}」移入归档？归档后不再出现在列表里，已生成的详情页不受影响。`)) return;
    setBusy(`archive-${product.id}`);
    setError("");
    try {
      await api(`/api/v1/products/${product.id}/archive`, { method: "POST" });
      setMessage(`「${product.name}」已归档。`);
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "归档失败。");
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">商品资产</p>
          <h1 className="page-title">商品库</h1>
          <p className="page-sub">
            一次录好商品资料（名称、价格、卖点、参数、图集），以后换模板重新生成详情页不用再填一遍。
          </p>
        </div>
        <button
          type="button"
          className="btn-primary"
          onClick={() => {
            setEditingId(null);
            setDraft(EMPTY);
            setOpen(true);
            setError("");
            setMessage("");
          }}
        >
          + 新建商品
        </button>
      </header>

      {error && <p className="notice-error mt-5">{error}</p>}
      {message && <p className="notice-success mt-5">{message}</p>}

      {open && (
        <form className="card mt-6 overflow-hidden" onSubmit={save}>
          <div className="card-head">
            <h2 className="card-title">{editingId ? "编辑商品" : "新建商品"}</h2>
            <button type="button" className="text-xs text-muted hover:text-ink" onClick={() => setOpen(false)}>
              收起
            </button>
          </div>
          <div className="grid gap-4 p-5 sm:p-6 lg:grid-cols-2">
            <label className="field">
              商品名称 *
              <input
                className="input"
                value={draft.name}
                onChange={(event) => setDraft({ ...draft, name: event.target.value })}
                placeholder="KONKA 三刀头电动剃须刀"
              />
            </label>
            <label className="field">
              价格
              <input
                className="input"
                value={draft.price}
                onChange={(event) => setDraft({ ...draft, price: event.target.value })}
                placeholder="¥299"
              />
            </label>
            <label className="field">
              品牌
              <input
                className="input"
                value={draft.brand}
                onChange={(event) => setDraft({ ...draft, brand: event.target.value })}
                placeholder="KONKA"
              />
            </label>
            <label className="field">
              品类
              <input
                className="input"
                value={draft.category}
                onChange={(event) => setDraft({ ...draft, category: event.target.value })}
                placeholder="个护 / 剃须刀"
              />
            </label>
            <label className="field lg:col-span-2">
              卖点（每行一条）
              <textarea
                className="input resize-y"
                rows={3}
                value={draft.points}
                onChange={(event) => setDraft({ ...draft, points: event.target.value })}
                placeholder={"三刀头旋转贴面结构\n蓝灰金属质感机身"}
              />
            </label>
            <label className="field lg:col-span-2">
              规格参数（每行一条）
              <textarea
                className="input resize-y"
                rows={3}
                value={draft.specifications}
                onChange={(event) => setDraft({ ...draft, specifications: event.target.value })}
                placeholder={"颜色：蓝灰\n电源：充电式"}
              />
            </label>

            <div className="lg:col-span-2">
              <p className="text-[13px] font-medium">默认模板</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {THEME_CHOICES.map((choice) => (
                  <button
                    key={choice.id}
                    type="button"
                    onClick={() => setDraft({ ...draft, theme: choice.id })}
                    className={`rounded-full border px-3 py-1.5 text-xs transition ${
                      draft.theme === choice.id
                        ? "border-ink bg-ink text-canvas"
                        : "border-line-strong bg-surface text-muted hover:border-brass/60"
                    }`}
                  >
                    {choice.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="lg:col-span-2">
              <div className="flex items-center justify-between">
                <p className="text-[13px] font-medium">商品图 · {draft.image_paths.length}/9</p>
                <label className="cursor-pointer text-xs font-medium text-brass hover:underline">
                  {busy === "upload" ? "上传中…" : "添加图片"}
                  <input
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    disabled={busy === "upload"}
                    multiple
                    onChange={uploadCover}
                    type="file"
                  />
                </label>
              </div>
              {draft.image_paths.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {draft.image_paths.map((path) => (
                    <figure key={path} className="relative h-16 w-16 overflow-hidden rounded-[10px] border border-line">
                      <img src={cover([path])} alt="" className="h-full w-full object-cover" />
                      <button
                        type="button"
                        className="absolute right-0.5 top-0.5 rounded-full bg-black/55 px-1 text-[10px] text-white"
                        onClick={() =>
                          setDraft({ ...draft, image_paths: draft.image_paths.filter((item) => item !== path) })
                        }
                      >
                        ×
                      </button>
                    </figure>
                  ))}
                </div>
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-3 border-t border-line px-5 py-4 sm:px-6">
            <button className="btn-primary" disabled={Boolean(busy)}>
              {busy === "save" ? "保存中…" : editingId ? "保存修改" : "保存商品"}
            </button>
            <button type="button" className="btn-ghost" onClick={() => setOpen(false)}>
              取消
            </button>
          </div>
        </form>
      )}

      <section className="mt-7">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h2 className="section-label">已存商品 · {products.length}</h2>
          <Link className="text-xs font-medium text-brass hover:underline" href="/products">
            去生成详情页 →
          </Link>
        </div>

        {products.length === 0 ? (
          <div className="mt-6 rounded-[16px] border border-dashed border-line-strong bg-surface/60 px-6 py-14 text-center">
            <p className="font-display text-[20px] text-ink">商品库还是空的</p>
            <p className="mx-auto mt-2 max-w-md text-[13px] leading-6 text-muted">
              把常用商品录进来：名称、价格、卖点、参数、图片存一次，之后换模板批量生成详情页时直接选用。
            </p>
          </div>
        ) : (
          <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {products.map((product) => {
              const source = cover(product.image_paths ?? []);
              return (
                <article className="card card-hover overflow-hidden" key={product.id}>
                  <div className="flex gap-3 p-3">
                    <div className="h-[86px] w-[86px] shrink-0 overflow-hidden rounded-[10px] border border-line bg-canvas">
                      {source ? (
                        <img src={source} alt={product.name} className="h-full w-full object-cover" />
                      ) : (
                        <div className="flex h-full items-center justify-center text-[10px] text-muted">无图</div>
                      )}
                    </div>
                    <div className="min-w-0 flex-1 py-0.5">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="line-clamp-2 text-[14px] font-medium leading-snug text-ink">{product.name}</h3>
                        <span className="chip-outline shrink-0">#{product.id}</span>
                      </div>
                      <p className="mt-1.5 text-[12px] text-muted">
                        {[product.brand, product.category].filter(Boolean).join(" · ") || "未填品牌品类"}
                      </p>
                      <p className="mt-1 font-display text-[18px] leading-none text-ink">
                        {product.price ? (/^[¥￥]/.test(product.price) ? product.price : `¥${product.price}`) : "未定价"}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5 px-3">
                    {(product.selling_points ?? []).slice(0, 3).map((point) => (
                      <span className="chip-brass" key={point}>
                        {point.length > 14 ? `${point.slice(0, 14)}…` : point}
                      </span>
                    ))}
                    <span className="chip-outline">版式 · {themeLabel(product.theme)}</span>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-line px-3 py-3">
                    <Link className="btn-primary btn-sm" href={`/products?product=${product.id}`}>
                      用这个生成
                    </Link>
                    <button type="button" className="btn-ghost btn-sm" onClick={() => edit(product)}>
                      编辑
                    </button>
                    <button
                      type="button"
                      className="btn-ghost btn-sm text-muted"
                      disabled={busy === `archive-${product.id}`}
                      onClick={() => void archive(product)}
                    >
                      归档
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
