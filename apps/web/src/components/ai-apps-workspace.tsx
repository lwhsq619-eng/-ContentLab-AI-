"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { apiRequest as api } from "@/lib/http";

type Field = {
  key: string;
  label: string;
  type: "image" | "audio" | "text";
  required: boolean;
  help: string;
  multiline: boolean;
  default: string;
  placeholder: string;
};

type AppSpec = {
  id: string;
  name: string;
  tagline: string;
  description: string;
  cost: number;
  output_kind: "image" | "video";
  output_hint: string;
  fields: Field[];
};

type JobFile = { index: number; name: string; kind: "image" | "video" };
type Job = {
  id: number;
  status: string;
  progress: number;
  error: string | null;
  created_at: string;
  current_step: string | null;
  input_data: {
    app_id?: string;
    values?: Record<string, string>;
    listing?: { hidden_images?: string[] };
  } | null;
  result: { files?: JobFile[]; remote?: string[]; download_error?: string } | null;
};

const STATUS_LABEL: Record<string, string> = {
  queued: "排队中",
  processing: "生成中",
  succeeded: "已完成",
  failed: "生成失败",
};

const IMAGE_TYPES = "image/jpeg,image/png,image/webp";
const AUDIO_TYPES = "audio/mpeg,audio/wav,audio/x-wav,audio/mp4,audio/ogg";

const basename = (path: string) => path.split("/").pop() ?? "";

/** 后端存的是 UTC，但没有带时区后缀；直接 new Date 会被当成本地时间，差 8 小时。 */
const asUtc = (value: string) =>
  /[zZ]$|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`;

const elapsedMinutes = (value: string) =>
  Math.max(1, Math.round((Date.now() - new Date(asUtc(value)).getTime()) / 60000));

export function AiAppsWorkspace() {
  const [apps, setApps] = useState<AppSpec[]>([]);
  const [activeId, setActiveId] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [labels, setLabels] = useState<Record<string, string>>({});
  const [uploading, setUploading] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const requestKey = useRef("");

  const active = useMemo(() => apps.find((item) => item.id === activeId), [apps, activeId]);
  const mediaFields = useMemo(
    () => (active ? active.fields.filter((field) => field.type !== "text") : []),
    [active],
  );
  const paramFields = useMemo(
    () => (active ? active.fields.filter((field) => field.type === "text") : []),
    [active],
  );

  useEffect(() => {
    api<{ items: AppSpec[] }>("/api/v1/ai-apps")
      .then((data) => {
        setApps(data.items);
        if (data.items.length) setActiveId(data.items[0].id);
      })
      .catch((caught) => setError(caught instanceof Error ? caught.message : "应用列表加载失败。"));
  }, []);

  useEffect(() => {
    if (!active) return;
    const init: Record<string, string> = {};
    active.fields.forEach((field) => {
      if (field.type === "text") init[field.key] = field.default;
    });
    setValues(init);
    setLabels({});
    setConsent(false);
    setError("");
    setMessage("");
    requestKey.current = "";
  }, [active]);

  const refresh = useCallback(async (appId: string) => {
    if (!appId) return;
    try {
      setJobs((await api<{ items: Job[] }>(`/api/v1/ai-apps/jobs?app_id=${appId}`)).items);
    } catch {
      /* 轮询失败不打扰用户 */
    }
  }, []);

  useEffect(() => {
    void refresh(activeId);
    const timer = window.setInterval(() => void refresh(activeId), 5000);
    return () => window.clearInterval(timer);
  }, [activeId, refresh]);

  async function upload(file: File, field: Field) {
    setError("");
    setUploading(field.key);
    try {
      const form = new FormData();
      form.append("file", file);
      const endpoint = field.type === "image" ? "/api/v1/uploads/images" : "/api/v1/uploads/sources";
      const uploaded = await api<{ path: string }>(endpoint, { method: "POST", body: form });
      setValues((prev) => ({ ...prev, [field.key]: uploaded.path }));
      setLabels((prev) => ({ ...prev, [field.key]: file.name }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "上传失败，请重试。");
    } finally {
      setUploading("");
    }
  }

  async function submit() {
    if (!active) return;
    const missing = active.fields.filter((field) => field.required && !values[field.key]);
    if (missing.length) {
      setError(`还差：${missing.map((field) => field.label).join("、")}`);
      return;
    }
    if (active.output_kind === "video" && !consent) {
      setError("请先确认你拥有这些素材的使用授权。");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (!requestKey.current) requestKey.current = crypto.randomUUID();
      await api(`/api/v1/ai-apps/${active.id}/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey.current },
        body: JSON.stringify({ values, consent }),
      });
      requestKey.current = "";
      setMessage(`已提交，扣除 ${active.cost} 点。生成失败会自动原额退回。`);
      await refresh(active.id);
    } catch (caught) {
      requestKey.current = "";
      setError(caught instanceof Error ? caught.message : "提交失败。");
    } finally {
      setBusy(false);
    }
  }

  function refill(job: Job) {
    const saved = job.input_data?.values ?? {};
    setValues((prev) => ({ ...prev, ...saved }));
    setError("");
    setMessage("已把上次的参数填回表单，确认无误再点生成。");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div>
      <header className="mb-7">
        <p className="eyebrow">AI 应用</p>
        <h1 className="page-title">三个成片工具</h1>
        <p className="page-sub">
          都是 RunningHub 上已经发布好的应用，不用自己搭工作流：选一个，传素材、填几句话就出结果。按次扣点，没出片原额退回。
        </p>
      </header>

      <div className="mb-5 flex flex-wrap gap-2">
        {apps.map((app) => {
          const selected = app.id === activeId;
          return (
            <button
              key={app.id}
              type="button"
              onClick={() => setActiveId(app.id)}
              className={`rounded-full border px-4 py-2 text-[12.5px] transition ${
                selected
                  ? "border-ink bg-ink text-canvas"
                  : "border-line-strong bg-surface text-ink hover:border-brass/70"
              }`}
            >
              {app.name}
              <span className={`ml-2 tabular-nums ${selected ? "text-canvas/70" : "text-muted"}`}>
                {app.cost} 点
              </span>
            </button>
          );
        })}
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(360px,0.95fr)]">
        {active && (
          <section className="card">
            <div className="card-head">
              <div>
                <h2 className="card-title">新建 · {active.name}</h2>
                <p className="mt-1 text-[12px] text-muted">{active.tagline}</p>
              </div>
              <span className="text-xs text-muted">{active.cost} 点 / 次</span>
            </div>

            <div className="space-y-6 p-6">
              <p className="text-[12.5px] leading-6 text-muted">{active.description}</p>

              <div>
                <div className="mb-3 flex items-baseline gap-2">
                  <span className="text-[11px] font-medium tracking-wide text-muted">步骤 1</span>
                  <h3 className="text-sm font-medium text-ink">上传素材</h3>
                  <span className="ml-auto text-[11px] text-muted">
                    {active.id === "detail-sheet" || active.id === "product-grid" ? "产品图必传，参考图可选" : "图片与音频都必传"}
                  </span>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  {mediaFields.map((field) => {
                    const path = values[field.key];
                    return (
                      <div
                        key={field.key}
                        className={mediaFields.length === 1 ? "sm:col-span-2" : undefined}
                      >
                        <div className="mb-2">
                          <div className="flex items-baseline gap-1.5">
                            <span className="text-[12.5px] font-medium text-ink">
                              {field.label}
                            </span>
                            {field.required && <span className="text-brass">*</span>}
                          </div>
                          {field.help && (
                            <p className="mt-0.5 text-[11px] leading-5 text-muted">{field.help}</p>
                          )}
                        </div>

                        {path ? (
                          <div className="flex items-start gap-4 rounded-[12px] border border-line bg-canvas/70 p-3">
                            {field.type === "image" ? (
                              <img
                                src={`/api/v1/uploads/images/${basename(path)}`}
                                alt={labels[field.key] ?? field.label}
                                className="h-[112px] w-[112px] shrink-0 rounded-lg border border-line bg-white object-cover"
                              />
                            ) : (
                              <span className="flex h-[112px] w-[112px] shrink-0 items-center justify-center rounded-lg border border-line bg-white text-[11px] text-muted">
                                音频
                              </span>
                            )}
                            <div className="min-w-0 flex-1">
                              <p className="truncate text-sm font-medium text-ink">
                                {labels[field.key] ?? "已上传"}
                              </p>
                              {field.type === "audio" && (
                                <audio
                                  className="mt-2 w-full"
                                  controls
                                  src={`/api/v1/uploads/files/${basename(path)}`}
                                />
                              )}
                              <button
                                type="button"
                                className="btn-ghost btn-sm mt-2"
                                disabled={uploading === field.key}
                                onClick={() => setValues({ ...values, [field.key]: "" })}
                              >
                                重新上传
                              </button>
                            </div>
                          </div>
                        ) : (
                          <label
                            className={`flex cursor-pointer flex-col items-center justify-center gap-1 rounded-[12px] border border-dashed border-line-strong bg-canvas/70 px-3 py-5 text-center transition-colors hover:border-brass/70 hover:bg-brass-soft/40 ${
                              uploading === field.key ? "opacity-60" : ""
                            }`}
                          >
                            <span className="text-sm font-medium text-ink">
                              {uploading === field.key ? "正在上传…" : `点击选择${field.label}`}
                            </span>
                            <span className="text-xs text-muted">
                              {field.type === "image"
                                ? "JPG / PNG / WebP，单张不超过 5 MB"
                                : "MP3 / WAV / M4A / OGG，不超过 10 MB"}
                            </span>
                            <input
                              className="hidden"
                              type="file"
                              accept={field.type === "image" ? IMAGE_TYPES : AUDIO_TYPES}
                              disabled={uploading === field.key}
                              onChange={(event) => {
                                const file = event.target.files?.[0];
                                event.target.value = "";
                                if (file) void upload(file, field);
                              }}
                            />
                          </label>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              <div>
                <div className="mb-3 flex items-baseline gap-2">
                  <span className="text-[11px] font-medium tracking-wide text-muted">步骤 2</span>
                  <h3 className="text-sm font-medium text-ink">生成参数</h3>
                  <span className="ml-auto text-[11px] text-muted">都有默认值，不懂就别改</span>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  {paramFields.map((field) => (
                    <div
                      key={field.key}
                      className={field.multiline ? "sm:col-span-2" : undefined}
                    >
                      <label className="mb-1.5 flex items-baseline gap-1.5 text-[12.5px] font-medium text-ink">
                        {field.label}
                        {field.required && <span className="text-brass">*</span>}
                      </label>
                      {field.multiline ? (
                        <textarea
                          className="input resize-y"
                          rows={4}
                          value={values[field.key] ?? ""}
                          placeholder={field.placeholder}
                          onChange={(event) => setValues({ ...values, [field.key]: event.target.value })}
                        />
                      ) : (
                        <input
                          className="input"
                          value={values[field.key] ?? ""}
                          placeholder={field.placeholder}
                          onChange={(event) => setValues({ ...values, [field.key]: event.target.value })}
                        />
                      )}
                      {field.help && <p className="mt-1.5 text-[11px] leading-5 text-muted">{field.help}</p>}
                    </div>
                  ))}
                </div>
              </div>

              {active.output_kind === "video" && (
                <label className="flex items-start gap-2 rounded-[12px] border border-line bg-canvas/60 p-3 text-[12px] leading-6 text-muted">
                  <input
                    className="mt-1"
                    type="checkbox"
                    checked={consent}
                    onChange={(event) => setConsent(event.target.checked)}
                  />
                  <span>
                    我确认拥有图片与音频中人物肖像、声音的使用授权，也拥有全部素材版权，生成内容仅本人可见。
                  </span>
                </label>
              )}

              {error && <p className="notice-error">{error}</p>}
              {message && <p className="notice-success">{message}</p>}

              <div className="border-t border-line pt-5">
                <button
                  className="btn-primary w-full"
                  disabled={busy || Boolean(uploading)}
                  onClick={() => void submit()}
                >
                  {busy ? "提交中…" : `生成 · ${active.cost} 点`}
                </button>
                <p className="mt-3 text-[11.5px] leading-5 text-muted">
                  {active.id === "detail-sheet"
                    ? "一般 2–4 分钟出多屏长图，最长等 20 分钟。"
                    : active.id === "product-grid"
                      ? "一般 3–5 分钟出 6 张主图，最长等 30 分钟。"
                      : active.id === "infinite-talk"
                      ? "这个排队比较长，通常 10–20 分钟，最长等 30 分钟。"
                      : "通常 2–5 分钟出片，说话、唱歌都能对。"}
                  超时或失败自动原额退回，不会出现「扣了点没东西」。
                </p>
              </div>
            </div>
          </section>
        )}

        <section className="card lg:sticky lg:top-6">
          <div className="card-head">
            <h2 className="card-title">我的任务</h2>
            <div className="flex items-center gap-3">
              <span className="text-[11px] text-muted">每 5 秒刷新</span>
              <button
                type="button"
                className="text-xs text-brass hover:underline"
                onClick={() => void refresh(activeId)}
              >
                立即刷新
              </button>
            </div>
          </div>

          <div className="max-h-[calc(100vh-186px)] space-y-4 overflow-y-auto p-4">
            {jobs.length === 0 ? (
              <div className="rounded-[12px] border border-dashed border-line-strong bg-canvas/60 px-4 py-10 text-center text-[12.5px] leading-6 text-muted">
                这个应用还没有任务。
                <br />
                左侧传素材、点生成，结果会出现在这里。
              </div>
            ) : (
              jobs.map((job) => (
                <article className="rounded-[14px] border border-line bg-surface p-4" key={job.id}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-[13px] font-medium">任务 #{job.id}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] ${
                          job.status === "succeeded"
                            ? "bg-brand-soft text-brand"
                            : job.status === "failed"
                              ? "bg-[#fbeee8] text-[#8c3b22]"
                              : "bg-brass-soft text-brass"
                        }`}
                      >
                        {STATUS_LABEL[job.status] ?? job.status}
                      </span>
                      {(job.status === "queued" || job.status === "processing") && (
                        <span className="text-[11px] tabular-nums text-muted">{job.progress}%</span>
                      )}
                    </div>
                    <span className="text-[11px] text-muted">
                      {new Date(asUtc(job.created_at)).toLocaleString("zh-CN", {
                        month: "2-digit",
                        day: "2-digit",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                  </div>

                  {(job.status === "queued" || job.status === "processing") && (
                    <>
                      <div className="mt-3 h-1 w-full overflow-hidden rounded-full bg-line">
                        <div
                          className="h-full bg-brass transition-all"
                          style={{ width: `${Math.max(job.progress, 4)}%` }}
                        />
                      </div>
                      <p className="mt-2 text-[11.5px] leading-5 text-muted">
                        {job.status === "queued"
                          ? job.current_step === "local_queue"
                            ? "前面还有一条任务在跑，这条已排进本机队列；前一条结束会自动开始，不用重复提交。"
                            : `已提交 ${elapsedMinutes(job.created_at)} 分钟，前面没有别的任务，是 RunningHub 机房在排这张卡；开始跑之后进度条会继续走。超过 30 分钟没动静会自动原额退款。`
                          : `已跑了 ${elapsedMinutes(job.created_at)} 分钟，成片出来后会直接出现在这里，可在线播放或下载。`}
                      </p>
                    </>
                  )}

                  {job.error && <p className="mt-2 text-[12px] leading-5 text-[#8c3b22]">{job.error}</p>}

                  {(job.input_data?.app_id === "detail-sheet" || job.input_data?.app_id === "product-grid") && job.status === "succeeded" ? (
                    <DetailResultCard job={job} />
                  ) : job.result?.files?.length ? (
                    <div className="mt-3 space-y-2">
                      {job.result.files.map((file) => {
                        const src = `/api/v1/ai-apps/jobs/${job.id}/files/${file.name}`;
                        return file.kind === "video" ? (
                          <video
                            key={file.name}
                            className="w-full rounded-[10px] border border-line bg-black"
                            controls
                            playsInline
                            src={src}
                          />
                        ) : (
                          <a key={file.name} href={src} target="_blank" rel="noreferrer" className="block">
                            <img
                              src={src}
                              alt={file.name}
                              className="w-full rounded-[10px] border border-line"
                            />
                          </a>
                        );
                      })}
                    </div>
                  ) : job.status === "succeeded" && job.result?.remote?.length ? (
                    <div className="mt-3 space-y-2">
                      {job.result.remote.map((url) => {
                        const isVideo = /\.(mp4|webm|mov)(\?|$)/i.test(url);
                        return isVideo ? (
                          <video
                            key={url}
                            className="w-full rounded-[10px] border border-line bg-black"
                            controls
                            playsInline
                            src={url}
                          />
                        ) : (
                          <a key={url} href={url} target="_blank" rel="noreferrer" className="block">
                            <img src={url} alt="生成结果" className="w-full rounded-[10px] border border-line" />
                          </a>
                        );
                      })}
                      <p className="text-[11px] leading-5 text-muted">
                        成片已生成，本机转存失败，先直接播 RunningHub 的临时地址；地址过期前可右键另存。
                      </p>
                    </div>
                  ) : null}

                  {job.status === "failed" && (
                    <button type="button" className="btn-ghost btn-sm mt-3" onClick={() => refill(job)}>
                      带回上次参数
                    </button>
                  )}
                </article>
              ))
            )}
          </div>
        </section>
      </div>
    </div>
  );
}

function DetailResultCard({ job }: { job: Job }) {
  const hidden = job.input_data?.listing?.hidden_images ?? [];
  const images = (job.result?.files ?? []).filter(
    (file) => file.kind === "image" && !hidden.includes(file.name),
  );
  if (!images.length) {
    return (
      <p className="mt-3 rounded-[10px] border border-dashed border-line px-3 py-4 text-[12px] text-muted">
        这条任务显示已完成，但没有拿到图片文件。
      </p>
    );
  }
  return (
    <Link
      href={`/detail/${job.id}`}
      className="group mt-3 block overflow-hidden rounded-[12px] border border-line bg-[#141210]"
    >
      <div className="grid grid-cols-3 gap-px bg-white/10">
        {images.slice(0, 3).map((file) => (
          <img
            key={file.name}
            src={`/api/v1/ai-apps/jobs/${job.id}/files/${file.name}`}
            alt={file.name}
            className="h-[86px] w-full object-cover transition duration-500 group-hover:scale-[1.04]"
          />
        ))}
      </div>
      <div className="flex items-center justify-between gap-3 px-3.5 py-3 text-canvas">
        <div className="min-w-0">
          <p className="text-[12.5px] font-medium">电商主图 · {images.length} 张</p>
          <p className="mt-0.5 text-[11px] text-canvas/55">
            按顺序左右翻页，主图、卖点、细节一次看完
          </p>
        </div>
        <span className="shrink-0 rounded-full bg-white/10 px-3 py-1 text-[11px] text-canvas transition group-hover:bg-white/20">
          查看图册 →
        </span>
      </div>
    </Link>
  );
}
