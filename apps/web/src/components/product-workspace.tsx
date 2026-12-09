"use client";

import { useCallback, useEffect, useRef, useState, type ChangeEvent } from "react";

import { apiRequest as api } from "@/lib/http";
import { modeLabel, themeLabel } from "@/lib/i18n";

type JsonRecord = Record<string, unknown>;
type ImageItem = { path: string; name: string };
type ProviderInfo = { name: string; live: boolean };
type TemplateColors = { bg: string; ink: string; accent: string; surface?: string };
type Template = {
  id: string;
  name: string;
  layout: string;
  tag: string;
  desc: string;
  colors: TemplateColors;
};
type LibraryProduct = {
  id: number;
  name: string;
  price: string;
  brand: string;
  category: string;
  selling_points: string[];
  specifications: string;
  theme: string;
  image_paths: string[];
};
type AIAppJob = {
  id: number;
  status: string;
  result?: { files?: { kind?: string }[] } | null;
  error?: string | null;
};

const MAX_IMAGES = 9;
const LAYOUT_TAG: Record<string, string> = {
  classic: "经典长页",
  editorial: "编辑式",
  aplus: "A+ 模块",
};
const FACT_LABELS: Record<string, string> = {
  brand: "品牌",
  category: "品类",
  color: "颜色",
  material: "材质",
  shape: "外形",
  visible_features: "外观特征",
  packaging: "包装",
  text_in_image: "图中文字",
  style: "风格",
  product_name: "商品名称",
};


function Message({ message, error }: { message: string; error: string }) {
  if (error) return <p aria-live="polite" className="notice-error">{error}</p>;
  if (message) return <p aria-live="polite" className="notice-success">{message}</p>;
  return null;
}

function Field({ label, ...props }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return <label className="field">{label}<input {...props} className="input" /></label>;
}

function Area({ label, ...props }: { label: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <label className="field">{label}<textarea {...props} className="input resize-y" /></label>;
}

function imageSrc(path: string): string {
  return `/api/v1/uploads/images/${path.split("/").pop() ?? ""}`;
}

export function ProductWorkspace() {
  const requestKey = useRef("");
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [points, setPoints] = useState("");
  const [specifications, setSpecifications] = useState("");
  const [theme, setTheme] = useState("sage");
  const [images, setImages] = useState<ImageItem[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [products, setProducts] = useState<LibraryProduct[]>([]);
  const [productId, setProductId] = useState("");
  const [page, setPage] = useState<JsonRecord | null>(null);
  const [pages, setPages] = useState<JsonRecord[]>([]);
  const [providers, setProviders] = useState<Record<string, ProviderInfo> | null>(null);
  const [previewKey, setPreviewKey] = useState(0);
  const [webJobId, setWebJobId] = useState<number | null>(null);
  const [bookStatus, setBookStatus] = useState<"idle" | "running" | "succeeded" | "failed">("idle");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState("");
  const skipFirstDraftSave = useRef(true);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem("tuyu:product-draft");
      if (!raw) return;
      const draft = JSON.parse(raw) as {
        name?: string;
        price?: string;
        points?: string;
        specifications?: string;
        images?: ImageItem[];
        theme?: string;
        productId?: string;
      };
      if (draft.name) setName(draft.name);
      if (draft.price) setPrice(draft.price);
      if (draft.points) setPoints(draft.points);
      if (draft.specifications) setSpecifications(draft.specifications);
      if (draft.theme) setTheme(draft.theme);
      if (draft.productId) setProductId(draft.productId);
      if (Array.isArray(draft.images)) setImages(draft.images);
    } catch {
      /* 草稿损坏时忽略 */
    }
  }, []);

  useEffect(() => {
    if (skipFirstDraftSave.current) {
      skipFirstDraftSave.current = false;
      return;
    }
    try {
      window.localStorage.setItem(
        "tuyu:product-draft",
        JSON.stringify({ name, price, points, specifications, images, theme, productId }),
      );
    } catch {
      /* 本地存储不可用时忽略 */
    }
  }, [name, price, points, specifications, images, theme, productId]);

  const refreshPages = useCallback(async () => {
    try {
      setPages((await api<{ items: JsonRecord[] }>("/api/v1/product-pages")).items);
    } catch {
      /* history is optional */
    }
  }, []);

  const refreshProducts = useCallback(async () => {
    try {
      setProducts((await api<{ items: LibraryProduct[] }>("/api/v1/products")).items);
    } catch {
      /* 商品库为空也能正常生成 */
    }
  }, []);

  useEffect(() => {
    const signature = images[0]?.path ?? "";
    if (!signature) {
      setWebJobId(null);
      setBookStatus("idle");
      return;
    }
    try {
      const saved = JSON.parse(window.localStorage.getItem("tuyu:detail-book") ?? "null") as
        | { id?: number; image?: string }
        | null;
      if (saved?.id && saved.image === signature) {
        setWebJobId(Number(saved.id));
        setBookStatus("running");
      } else {
        setWebJobId(null);
        setBookStatus("idle");
      }
    } catch {
      setWebJobId(null);
      setBookStatus("idle");
    }
  }, [images]);

  useEffect(() => {
    if (!webJobId) return;
    let stopped = false;
    let timer = 0;
    const poll = async () => {
      try {
        const result = await api<{ item: AIAppJob }>(`/api/v1/ai-apps/jobs/${webJobId}`);
        const job = result.item;
        if (stopped || !job) return;
        if (job.status === "succeeded") {
          setBookStatus("succeeded");
          setPreviewKey(Date.now());
          setMessage("产品图册已生成。左右翻页即可查看。");
          return;
        }
        if (job.status === "failed") {
          setBookStatus("failed");
          setError(job.error || "产品图册生成失败，点数已自动退回。");
          return;
        }
        setBookStatus("running");
        timer = window.setTimeout(poll, 3000);
      } catch {
        if (!stopped) timer = window.setTimeout(poll, 5000);
      }
    };
    void poll();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [webJobId]);

  const loadProduct = useCallback(async (id: number) => {
    try {
      const list = (await api<{ items: LibraryProduct[] }>("/api/v1/products")).items;
      const item = list.find((row) => row.id === id);
      if (!item) return;
      setProductId(String(item.id));
      setName(item.name);
      setPrice(item.price);
      setPoints((item.selling_points ?? []).join("\n"));
      setSpecifications(item.specifications ?? "");
      setTheme(item.theme || "sage");
      setImages((item.image_paths ?? []).map((path) => ({ path, name: path.split("/").pop() ?? path })));
      setMessage(`已从商品库带入「${item.name}」。`);
    } catch {
      /* 忽略带入失败 */
    }
  }, []);

  useEffect(() => {
    void refreshPages();
    void refreshProducts();
    api<{ items: Template[] }>("/api/v1/page-templates")
      .then((result) => setTemplates(result.items))
      .catch(() => setTemplates([]));
    api<Record<string, ProviderInfo>>("/api/v1/providers")
      .then(setProviders)
      .catch(() => setProviders(null));
    // 商品库「用这个生成」跳过来时带 ?product=ID
    const requested = Number(new URLSearchParams(window.location.search).get("product"));
    if (requested) void loadProduct(requested);
  }, [refreshPages, refreshProducts, loadProduct]);

  const data = (page?.data ?? {}) as JsonRecord;
  const sections = (data.sections as JsonRecord[] | undefined) ?? [];
  const highlights = (data.highlights as JsonRecord[] | undefined) ?? [];
  const pageImages = ((page?.image_paths as string[] | null) ?? (page?.image_path ? [String(page.image_path)] : [])).filter(Boolean);
  const specs = (data.specs as JsonRecord[] | undefined) ?? [];
  const faq = (data.faq as JsonRecord[] | undefined) ?? [];

  function updateData(patch: JsonRecord) {
    setPage((current) => (current ? { ...current, data: { ...(current.data as JsonRecord), ...patch } } : current));
  }

  function updateItem(key: string, index: number, patch: JsonRecord) {
    const list = [...((page?.data as JsonRecord)[key] as JsonRecord[])];
    list[index] = { ...list[index], ...patch };
    updateData({ [key]: list });
  }

  function removeItem(key: string, index: number) {
    updateData({ [key]: ((page?.data as JsonRecord)[key] as JsonRecord[]).filter((_, i) => i !== index) });
  }

  function moveSection(index: number, offset: number) {
    const list = [...sections];
    const target = index + offset;
    if (target < 0 || target >= list.length) return;
    [list[index], list[target]] = [list[target], list[index]];
    updateData({ sections: list });
  }

  async function uploadFiles(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length) return;
    setBusy("upload");
    setError("");
    setMessage("");
    const available = MAX_IMAGES - images.length;
    if (available <= 0) {
      setError(`最多上传 ${MAX_IMAGES} 张商品图。`);
      setBusy("");
      return;
    }
    const uploaded: ImageItem[] = [];
    try {
      for (const file of files.slice(0, available)) {
        const form = new FormData();
        form.set("file", file);
        const result = await api<{ path: string }>("/api/v1/uploads/images", { method: "POST", body: form });
        uploaded.push({ path: result.path, name: file.name });
      }
      setImages((current) => [...current, ...uploaded].slice(0, MAX_IMAGES));
      setMessage(`已上传 ${uploaded.length} 张商品图（共 ${images.length + uploaded.length} 张）。`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "图片上传失败。");
    } finally {
      setBusy("");
    }
  }

  async function analyzeImages() {
    if (!images.length) {
      setError("请先上传商品图。");
      return;
    }
    setBusy("analyze");
    setError("");
    setMessage("");
    try {
      const result = await api<{ facts: Record<string, string>; provider: string; analyzed_images: number }>(
        "/api/v1/product-images/analyze",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image_paths: images.map((item) => item.path) }),
        },
      );
      if (!name.trim() && result.facts.product_name) setName(result.facts.product_name);
      const features = result.facts.visible_features;
      if (!points.trim() && features) {
        setPoints(features.split(/[；;]/).map((item) => item.trim()).filter(Boolean).join("\n"));
      }
      if (!specifications.trim()) {
        const entries = Object.entries(result.facts)
          .filter(([key]) => !["product_name", "visible_features"].includes(key))
          .slice(0, 6);
        if (entries.length) {
          setSpecifications(entries.map(([key, value]) => `${FACT_LABELS[key] ?? key}：${value}`).join("\n"));
        }
      }
      setMessage(`AI 已识别 ${result.analyzed_images} 张图片（${result.provider}），可继续补充后生成。`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "图片识别失败。");
    } finally {
      setBusy("");
    }
  }

  async function generate(event: React.FormEvent) {
    event.preventDefault();
    setBusy("generate");
    setError("");
    setMessage("");
    if (!points.trim()) {
      setError("请至少填写一条卖点，或先用 AI 识别商品图。");
      setBusy("");
      return;
    }
    if (!images.length) {
      setError("请先上传一张商品主图。");
      setBusy("");
      return;
    }
    try {
      if (!requestKey.current) requestKey.current = crypto.randomUUID();
      const brief = [
        `【商品】${name.trim()}`,
        price.trim() ? `【价格】${price.trim()} 元` : "",
        "【用途】电商主图，中文排版，突出商品本体和核心卖点，画面干净、有商业摄影质感。",
        "【卖点】",
        ...points.split("\n").map((item) => item.trim()).filter(Boolean).map((item) => `· ${item}`),
        specifications.trim() ? "【规格】\n" + specifications.trim() : "",
      ]
        .filter(Boolean)
        .join("\n")
        .slice(0, 5900);
      const values: Record<string, string> = {
        product_image: images[0].path,
        ref_1: images[1]?.path ?? images[0].path,
        ref_2: images[2]?.path ?? images[0].path,
        ref_3: images[3]?.path ?? images[0].path,
        brief,
      };
      const job = await api<AIAppJob>("/api/v1/ai-apps/product-grid/run", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey.current },
        body: JSON.stringify({ values, consent: true }),
      });
      requestKey.current = "";
      setWebJobId(job.id);
      setBookStatus("running");
      window.localStorage.setItem(
        "tuyu:detail-book",
        JSON.stringify({ id: job.id, image: images[0].path }),
      );
      try {
        await api(`/api/v1/ai-apps/jobs/${job.id}/listing`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: name.trim(),
            brand: "图语严选",
            price: Number(String(price).replace(/[^\d.]/g, "")) || 0,
            tags: [],
          }),
        });
      } catch {
        /* 标题稍后仍可在图册里管理 */
      }
      setMessage("已提交 AI 生成，预计 3–5 分钟，完成后这里会自动出现。");
    } catch (caught) {
      requestKey.current = "";
      setError(caught instanceof Error ? caught.message : "生成失败，点数已自动退回。");
    } finally {
      setBusy("");
    }
  }

  async function openPage(id: unknown) {
    setBusy("open");
    setError("");
    setMessage("");
    try {
      const result = await api<JsonRecord>(`/api/v1/product-pages/${String(id)}`);
      const pageData = result.data as JsonRecord;
      setPage(result);
      setTheme(String(result.theme ?? "sage"));
      setName(String(pageData.title ?? ""));
      setPrice(String(pageData.price ?? ""));
      const paths = (result.image_paths as string[] | null) ?? (result.image_path ? [String(result.image_path)] : []);
      setImages(paths.map((path) => ({ path, name: path.split("/").pop() ?? path })));
      setPreviewKey(Date.now());
      setMessage(`已打开「${String(result.title)}」。`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "页面加载失败。");
    } finally {
      setBusy("");
    }
  }

  async function save() {
    if (!page) return;
    setBusy("save");
    setError("");
    try {
      const pageData = { ...(page.data as JsonRecord), title: String(page.title) };
      const result = await api<JsonRecord>(`/api/v1/product-pages/${String(page.id)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: page.title, theme, data: pageData }),
      });
      setPage(result);
      setPreviewKey(Date.now());
      setMessage("已保存，并记录了一个历史版本。");
      await refreshPages();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "保存失败。");
    } finally {
      setBusy("");
    }
  }

  async function saveToLibrary() {
    if (!name.trim()) {
      setError("先填写商品名称，才能存进商品库。");
      return;
    }
    setBusy("library");
    setError("");
    setMessage("");
    try {
      const body = {
        name,
        price,
        brand: "",
        category: "",
        selling_points: points.split("\n").map((item) => item.trim()).filter(Boolean),
        specifications,
        theme,
        image_paths: images.map((item) => item.path),
      };
      const result = productId
        ? await api<{ id: number }>(`/api/v1/products/${productId}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          })
        : await api<{ id: number }>("/api/v1/products", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          });
      setProductId(String(result.id));
      await refreshProducts();
      setMessage(productId ? "商品库里的这条商品已更新。" : "已存进商品库，下次可直接带入。");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "存进商品库失败。");
    } finally {
      setBusy("");
    }
  }

  const live = Boolean(providers?.llm?.live && providers?.multimodal?.live);

  return (
    <div>
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">电商工作台</p>
          <h1 className="page-title">商品详情页</h1>
          <p className="page-sub">
            填写商品名称、卖点和规格，上传商品主图，AI 按描述生成 6 张电商主图。生成完成后在右侧一张一张左右翻页。
          </p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          {providers && (
            <>
              <span className={`rounded-full px-3 py-1 font-medium ${live ? "bg-brand-soft text-brand" : "bg-brass-soft text-brass"}`}>
                {live ? "真实 AI" : "演示模式"} · {providers.llm?.name}
              </span>
              <span className="chip-outline">识别 {providers.multimodal?.name}</span>
            </>
          )}
          <span className="chip-outline">支付：模拟</span>
        </div>
      </div>

      <div className="grid items-start gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <form onSubmit={generate} className="card h-fit">
          <div className="card-head">
            <h2 className="card-title">商品信息</h2>
          </div>
          <div className="space-y-4 p-6">
          <Field label="商品名称" required value={name} onChange={(event) => setName(event.target.value)} placeholder="联想 Lenovo 头戴式蓝牙耳机 银白" />
          <Field label="价格" required value={price} onChange={(event) => setPrice(event.target.value)} placeholder="¥399" />
          <Area label="卖点（每行一条）" required rows={4} value={points} onChange={(event) => setPoints(event.target.value)} placeholder="右侧耳罩外侧有椭圆形面板、USB-C 充电口和一个旋钮" />
          <Area label="规格参数" rows={3} value={specifications} onChange={(event) => setSpecifications(event.target.value)} placeholder="每行一条，例如：颜色：银白色" />

          <div>
            <p className="text-sm font-medium">商品图片 · {images.length}/{MAX_IMAGES}</p>
            <label
              className={`mt-2 flex cursor-pointer items-center justify-between gap-3 rounded-lg border border-dashed border-line-strong bg-canvas px-4 py-3 text-sm transition hover:border-brand/40 hover:bg-brand-soft/50 ${
                images.length >= MAX_IMAGES ? "pointer-events-none opacity-50" : ""
              }`}
            >
              <span className="text-muted">{busy === "upload" ? "上传中…" : "点击选择图片，可多选"}</span>
              <span className="text-xs font-medium text-brand">浏览文件</span>
              <input
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                disabled={busy === "upload" || images.length >= MAX_IMAGES}
                multiple
                onChange={uploadFiles}
                type="file"
              />
            </label>
            <p className="mt-1.5 text-xs leading-5 text-muted">第 1 张是产品主图，后面的图会作为风格参考；JPEG / PNG / WebP，单张不超过 5 MB。</p>
            {images.length > 0 && (
              <div className="mt-3 grid grid-cols-4 gap-2">
                {images.map((image) => (
                  <figure key={image.path} className="group relative overflow-hidden rounded-lg border border-line bg-canvas">
                    <img src={imageSrc(image.path)} alt={image.name} className="h-16 w-full object-cover" />
                    <button
                      type="button"
                      onClick={() => setImages((current) => current.filter((item) => item.path !== image.path))}
                      className="absolute right-1 top-1 rounded-full bg-black/60 px-1.5 text-[10px] text-white"
                      aria-label={`移除 ${image.name}`}
                    >
                      ×
                    </button>
                  </figure>
                ))}
              </div>
            )}
            <button
              type="button"
              onClick={analyzeImages}
              disabled={busy === "analyze" || images.length === 0}
              className="btn-ghost mt-3 w-full border-brand/40 text-brand"
            >
              {busy === "analyze" ? "AI 识别中…" : "用 AI 识别商品图"}
            </button>
          </div>

          {products.length > 0 && (
            <label className="block text-[13px] font-medium">
              从商品库带入
              <select
                value={productId}
                onChange={(event) => {
                  const value = event.target.value;
                  setProductId(value);
                  if (value) void loadProduct(Number(value));
                }}
                className="input"
              >
                <option value="">手动填写</option>
                {products.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                    {item.price ? ` · ${item.price}` : ""}
                  </option>
                ))}
              </select>
            </label>
          )}

          <Message message={message} error={error} />
          <button disabled={Boolean(busy)} className="btn-primary w-full">
            {busy === "generate" ? "提交中…" : "AI 生成 6 张主图 · 30 点"}
          </button>
          <button
            type="button"
            onClick={saveToLibrary}
            disabled={Boolean(busy)}
            className="btn-ghost w-full"
          >
            {busy === "library" ? "保存中…" : productId ? "更新商品库这条" : "存进商品库，下次直接用"}
          </button>
          <p className="text-xs leading-5 text-muted">
            提交后由 AI 按商品描述和主图生成 6 张电商主图；失败会自动退回点数。
          </p>
          </div>
        </form>

        <section className="card min-w-0 overflow-hidden">
          <div className="card-head">
            <h2 className="card-title">实时预览</h2>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-brand/25 bg-brand-soft px-2.5 py-1 text-[11px] font-medium text-brand">
                产品图册
              </span>
            </div>
          </div>
          <div className="p-5 sm:p-6">
            <div className="overflow-hidden rounded-[12px] border border-line bg-[#0d0c0b]">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 bg-white/[0.04] px-4 py-2.5 text-canvas">
                <div className="flex items-center gap-2 text-[11px] text-canvas/60">
                  <span className="rounded-full bg-brass/15 px-2 py-0.5 text-brass">图册版</span>
                  {webJobId ? `任务 #${webJobId} · 一张一张左右翻页` : "生成后在这里出现"}
                </div>
                {webJobId && bookStatus === "succeeded" && (
                  <a className="rounded-full border border-white/20 px-3 py-1 text-[11px] text-canvas/80 transition hover:bg-white/10" href={`/detail/${webJobId}`} target="_blank" rel="noreferrer">
                    新窗口打开
                  </a>
                )}
              </div>
              {webJobId && bookStatus === "succeeded" ? (
                <iframe
                  key={previewKey}
                  title="产品介绍图册"
                  src={`/detail/${webJobId}?embed=1&v=${previewKey}`}
                  className="h-[980px] w-full bg-[#0d0c0b]"
                />
              ) : (
                <div className="flex h-[520px] flex-col items-center justify-center gap-3 px-6 text-center text-canvas">
                  {bookStatus === "running" ? (
                    <>
                      <span className="h-8 w-8 animate-spin rounded-full border-2 border-white/15 border-t-brass" />
                      <p className="font-display text-lg">AI 正在生成产品图册</p>
                      <p className="max-w-[320px] text-[12px] leading-5 text-canvas/50">
                        按你填写的商品名称、卖点和主图生成 6 张主图，通常需要 3–5 分钟。
                      </p>
                    </>
                  ) : bookStatus === "failed" ? (
                    <>
                      <p className="font-display text-lg">这次没有生成成功</p>
                      <p className="max-w-[340px] text-[12px] leading-5 text-canvas/50">{error || "点数已自动退回，可以重新提交。"}</p>
                    </>
                  ) : (
                    <>
                      <p className="font-display text-lg">还没有这只商品的图册</p>
                      <p className="max-w-[340px] text-[12px] leading-5 text-canvas/50">
                        填好描述、上传商品主图，点左侧“AI 生成产品图册”。这里不会显示别的商品。
                      </p>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        </section>
      </div>

      {page && (
        <section className="card mt-6 p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
            <h2 className="card-title">结构化内容</h2>
            <span className="text-xs text-muted">修改后点「保存版本」，预览会按服务端模板重新渲染。</span>
          </div>
          <div className="mt-5 grid gap-6 lg:grid-cols-2">
            <div className="space-y-3">
              <Field label="主标题" value={String(page.title ?? "")} onChange={(event) => setPage({ ...page, title: event.target.value })} />
              <Field label="副标题" value={String(data.subtitle ?? "")} onChange={(event) => updateData({ subtitle: event.target.value })} />
              <div className="grid grid-cols-2 gap-3">
                <Field label="角标" value={String(data.badge ?? "")} onChange={(event) => updateData({ badge: event.target.value })} />
                <Field label="价格" value={String(data.price ?? "")} onChange={(event) => updateData({ price: event.target.value })} />
              </div>
              <Area label="商品描述" rows={3} value={String(data.description ?? "")} onChange={(event) => updateData({ description: event.target.value })} />
              <Area
                label="卖点（每行一条）"
                rows={4}
                value={((data.selling_points as string[] | undefined) ?? []).join("\n")}
                onChange={(event) => updateData({ selling_points: event.target.value.split("\n").map((item) => item.trim()).filter(Boolean) })}
              />
              <div className="rounded-[12px] bg-canvas/70 p-4 text-xs leading-5 text-muted">
                <p>定位：{String(data.positioning ?? "")}</p>
                <p className="mt-1">人群：{String(data.target_audience ?? "")}</p>
              </div>
            </div>

            <div className="space-y-5">
              <div>
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">规格参数</p>
                  <button type="button" onClick={() => updateData({ specs: [...specs, { label: "参数名", value: "参数值" }] })} className="text-xs font-medium text-brand hover:underline">+ 添加</button>
                </div>
                <div className="mt-2 space-y-2">
                  {specs.map((spec, index) => (
                    <div key={index} className="flex gap-2">
                      <input value={String(spec.label ?? "")} onChange={(event) => updateItem("specs", index, { label: event.target.value })} className="input-sm w-1/3" />
                      <input value={String(spec.value ?? "")} onChange={(event) => updateItem("specs", index, { value: event.target.value })} className="input-sm flex-1" />
                      <button type="button" onClick={() => removeItem("specs", index)} className="text-xs text-red-700">删除</button>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">常见问题</p>
                  <button type="button" onClick={() => updateData({ faq: [...faq, { question: "问题", answer: "回答" }] })} className="text-xs font-medium text-brand hover:underline">+ 添加</button>
                </div>
                <div className="mt-2 space-y-2">
                  {faq.map((item, index) => (
                    <div key={index} className="rounded-lg border border-line p-2">
                      <input value={String(item.question ?? "")} onChange={(event) => updateItem("faq", index, { question: event.target.value })} className="w-full rounded-md px-2 py-1 text-xs outline-none" />
                      <textarea value={String(item.answer ?? "")} onChange={(event) => updateItem("faq", index, { answer: event.target.value })} rows={2} className="mt-1 w-full resize-y rounded-md px-2 py-1 text-xs text-muted outline-none" />
                      <button type="button" onClick={() => removeItem("faq", index)} className="mt-1 text-[11px] text-red-700">删除</button>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">内容小节</p>
                  <button type="button" onClick={() => updateData({ sections: [...sections, { type: "custom", title: "新小节", body: "编辑这段说明。" }] })} className="text-xs font-medium text-brand hover:underline">+ 添加</button>
                </div>
                <div className="mt-2 space-y-2">
                  {sections.map((section, index) => (
                    <article key={index} className="rounded-lg border border-line p-3">
                      <div className="flex items-center justify-between text-[11px] text-muted">
                        <span>{String(section.type ?? "custom")}</span>
                        <span className="flex gap-2">
                          <button type="button" onClick={() => moveSection(index, -1)}>上移</button>
                          <button type="button" onClick={() => moveSection(index, 1)}>下移</button>
                          <button type="button" onClick={() => removeItem("sections", index)} className="text-red-700">删除</button>
                        </span>
                      </div>
                      <input value={String(section.title ?? "")} onChange={(event) => updateItem("sections", index, { title: event.target.value })} className="mt-2 w-full rounded-md px-1 py-1 text-sm font-medium outline-none" />
                      <textarea value={String(section.body ?? "")} onChange={(event) => updateItem("sections", index, { body: event.target.value })} rows={2} className="mt-1 w-full resize-y rounded-md px-1 py-1 text-xs text-muted outline-none" />
                    </article>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">亮点</p>
                  <button type="button" onClick={() => updateData({ highlights: [...highlights, { title: "亮点", body: "说明" }] })} className="text-xs font-medium text-brand hover:underline">+ 添加</button>
                </div>
                <div className="mt-2 space-y-2">
                  {highlights.map((item, index) => (
                    <div key={index} className="flex gap-2">
                      <input value={String(item.title ?? "")} onChange={(event) => updateItem("highlights", index, { title: event.target.value })} className="input-sm w-1/3" />
                      <input value={String(item.body ?? "")} onChange={(event) => updateItem("highlights", index, { body: event.target.value })} className="input-sm flex-1" />
                      <button type="button" onClick={() => removeItem("highlights", index)} className="text-xs text-red-700">删除</button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      <section className="card mt-6 p-6">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h2 className="card-title">我的页面 · {pages.length}</h2>
          <button type="button" onClick={() => void refreshPages()} className="text-xs font-medium text-brand hover:underline">刷新</button>
        </div>
        {pages.length === 0 ? (
          <p className="mt-4 rounded-[12px] bg-canvas/70 p-5 text-sm text-muted">还没有生成的商品页。上传图片并生成第一页，或运行 seed 命令导入示例商品。</p>
        ) : (
          <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {pages.map((item) => {
              const pageData = item.data as JsonRecord;
              return (
                <article key={String(item.id)} className="rounded-[12px] border border-line p-5 transition hover:border-brand/30">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate text-[15px] font-medium text-ink">{String(item.title)}</p>
                      <p className="mt-1 text-xs text-muted">{String(pageData.price ?? "")} · {themeLabel(String(item.theme ?? "sage"))} · {modeLabel(String(pageData.mode ?? "demo"))}</p>
                    </div>
                    <span className="chip px-2 py-1 text-[10px]">#{String(item.id)}</span>
                  </div>
                  <div className="mt-3 flex gap-2 text-xs">
                    <button type="button" onClick={() => void openPage(item.id)} className="btn-primary btn-sm">打开</button>
                    <a className="btn-ghost btn-sm" href={`/api/v1/product-pages/${String(item.id)}/export.html?inline=1`} target="_blank" rel="noreferrer">预览</a>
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
