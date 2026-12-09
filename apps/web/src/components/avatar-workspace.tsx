"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { apiRequest as api } from "@/lib/http";
import { jobStatusLabel } from "@/lib/i18n";

type Job = {
  id: number;
  status: string;
  prompt: string;
  progress: number;
  result_url?: string | null;
  error?: string | null;
  created_at?: string;
  input_data?: {
    mode?: string;
    script?: string;
    audio_path?: string | null;
    audio_name?: string | null;
    video_path?: string;
    video_duration_ms?: number;
    aspect_ratio?: string;
  } | null;
  result?: { mode?: string; input_mode?: string; notice?: string; demo_refunded?: boolean } | null;
};

type PickedVideo = { file: File; path: string; durationMs: number; url: string };
type PickedAudio = { file: File; path: string; name: string };

const VIDEO_TYPES = ["video/mp4", "video/quicktime", "video/webm"];
const AUDIO_TYPES = ["audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4", "audio/ogg"];
const MAX_VIDEO_BYTES = 100 * 1024 * 1024;
const MAX_AUDIO_BYTES = 10 * 1024 * 1024;
const COST = 20;
const RATIOS = [
  { value: "9:16", label: "竖屏", box: "h-9 w-5" },
  { value: "16:9", label: "横屏", box: "h-5 w-9" },
  { value: "1:1", label: "方形", box: "h-7 w-7" },
];

// 后端把失败原因挂在 error 末尾（"... Reason: xxx"），这里只取人话那一段
function failureReason(error?: string | null): string {
  if (!error) return "";
  const marker = "Reason:";
  const index = error.indexOf(marker);
  return (index >= 0 ? error.slice(index + marker.length) : error).trim();
}

function StatusChip({ status, demo }: { status: string; demo?: boolean }) {
  const tone =
    status === "failed"
      ? "chip bg-red-50 text-red-700"
      : status === "succeeded"
        ? "chip"
        : "chip bg-amber-50 text-amber-700";
  const label = status === "succeeded" && demo ? "已完成 · 未出片" : jobStatusLabel(status);
  return <span className={tone}>{label}</span>;
}

async function probeDurationMs(file: File): Promise<number> {
  const url = URL.createObjectURL(file);
  try {
    const media = document.createElement("video");
    media.preload = "metadata";
    const duration = await new Promise<number>((resolve, reject) => {
      media.onloadedmetadata = () => resolve(media.duration * 1000);
      media.onerror = () => reject(new Error("这个视频读不出来，换一个 MP4、MOV 或 WebM 文件。"));
      media.src = url;
    });
    return duration;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function seconds(ms?: number | null): string {
  if (!ms) return "—";
  return `${(ms / 1000).toFixed(1)} 秒`;
}

export function AvatarWorkspace() {
  const requestKey = useRef("");
  const videoInput = useRef<HTMLInputElement>(null);
  const audioInput = useRef<HTMLInputElement>(null);

  const [video, setVideo] = useState<PickedVideo | null>(null);
  const [uploadingVideo, setUploadingVideo] = useState(false);
  const [mode, setMode] = useState<"script" | "audio">("script");
  const [scriptSupported, setScriptSupported] = useState(true);
  const [script, setScript] = useState("");
  const [audio, setAudio] = useState<PickedAudio | null>(null);
  const [uploadingAudio, setUploadingAudio] = useState(false);
  const [ratio, setRatio] = useState("9:16");
  const [consent, setConsent] = useState(false);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setJobs((await api<{ items: Job[] }>("/api/v1/avatar-jobs")).items);
    } catch {
      // 列表刷新失败不打断正在编辑的表单，保留上次数据
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      if (!document.hidden) void refresh();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  // 真实工作流只吃音频：先问后端支持什么，再把表单默认值摆对
  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const status = await api<{
          digital_human?: { supports_script?: boolean };
        }>("/api/v1/providers");
        const supported = status.digital_human?.supports_script !== false;
        if (!active) return;
        setScriptSupported(supported);
        if (!supported) setMode("audio");
      } catch {
        // 读不到就按支持处理，避免把本来能用的文案模式藏起来
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    return () => {
      if (video?.url) URL.revokeObjectURL(video.url);
    };
  }, [video]);

  async function pickVideo(file?: File | null) {
    if (!file) return;
    setError("");
    setMessage("");
    if (!VIDEO_TYPES.includes(file.type)) {
      setError("只支持 MP4、MOV、WebM 三种视频格式。");
      return;
    }
    if (file.size > MAX_VIDEO_BYTES) {
      setError("视频最大 100 MB，请压缩或剪短后再上传。");
      return;
    }
    setUploadingVideo(true);
    try {
      const durationMs = await probeDurationMs(file);
      if (durationMs < 2000 || durationMs > 60_000) {
        setError(`这段视频 ${(durationMs / 1000).toFixed(1)} 秒，需要用 2–60 秒的素材。`);
        return;
      }
      const from = new FormData();
      from.append("file", file);
      const uploaded = await api<{ path: string }>("/api/v1/uploads/videos", {
        method: "POST",
        body: from,
      });
      setVideo({ file, path: uploaded.path, durationMs, url: URL.createObjectURL(file) });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "视频上传失败，请重试。");
    } finally {
      setUploadingVideo(false);
    }
  }

  async function pickAudio(file?: File | null) {
    if (!file) return;
    setError("");
    setMessage("");
    if (!AUDIO_TYPES.includes(file.type)) {
      setError("音频只支持 MP3、WAV、M4A、OGG。");
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      setError("音频最大 10 MB。");
      return;
    }
    setUploadingAudio(true);
    try {
      const from = new FormData();
      from.append("file", file);
      const uploaded = await api<{ path: string }>("/api/v1/uploads/sources", {
        method: "POST",
        body: from,
      });
      setAudio({ file, path: uploaded.path, name: file.name });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "音频上传失败，请重试。");
    } finally {
      setUploadingAudio(false);
    }
  }

  const scriptReady = script.trim().length >= 10;
  const contentReady = mode === "script" ? scriptReady : Boolean(audio);
  const canSubmit = Boolean(video) && consent && contentReady && !busy && !uploadingVideo;

  function buildPayload() {
    if (!video) return null;
    return {
      video_path: video.path,
      mode,
      script: mode === "script" ? script.trim() : null,
      audio_path: mode === "audio" ? (audio?.path ?? null) : null,
      audio_name: mode === "audio" ? (audio?.name ?? null) : null,
      aspect_ratio: ratio,
      consent,
      video_duration_ms: Math.round(video.durationMs),
    };
  }

  async function submit(payload: ReturnType<typeof buildPayload>) {
    if (!payload) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (!requestKey.current) requestKey.current = crypto.randomUUID();
      await api("/api/v1/avatar-jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey.current },
        body: JSON.stringify(payload),
      });
      requestKey.current = "";
      setConfirming(false);
      setConsent(false);
      setMessage(`已提交，扣除 ${COST} 点；排队生成通常 1–3 分钟，没有产出成片会自动原额退回。`);
      await refresh();
    } catch (caught) {
      requestKey.current = "";
      setError(caught instanceof Error ? caught.message : "任务提交失败。");
      setConfirming(false);
    } finally {
      setBusy(false);
    }
  }

  async function retry(job: Job) {
    const data = job.input_data;
    if (!data?.video_path) {
      setError("这条任务的素材已失效，请重新上传视频。");
      return;
    }
    await submit({
      video_path: data.video_path,
      mode: data.mode === "audio" ? "audio" : "script",
      script: data.script || null,
      audio_path: data.audio_path ?? null,
      audio_name: data.audio_name ?? null,
      aspect_ratio: data.aspect_ratio ?? "9:16",
      consent: true,
      video_duration_ms: data.video_duration_ms ?? null,
    } as ReturnType<typeof buildPayload>);
  }

  return (
    <div>
      <header className="mb-8">
        <p className="eyebrow">视频工作台</p>
        <h1 className="page-title">数字人口播</h1>
        <p className="page-sub">
          {scriptSupported
            ? "上传一段真人视频，配上文字或音频，系统把口型对上去，输出一条完整口播视频。"
            : "上传一段真人视频和一段录音，系统把口型换成录音里的声音，输出一条完整口播视频。"}
        </p>
      </header>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(340px,0.9fr)]">
        <section className="card">
          <div className="card-head">
            <h2 className="card-title">新建口播视频</h2>
            <span className="text-xs text-muted">{COST} 点 / 次</span>
          </div>

          <div className="space-y-6 p-6">
            {/* 步骤 1：真人视频 */}
            <div>
              <div className="mb-3 flex items-baseline gap-2">
                <span className="text-[11px] font-medium tracking-wide text-muted">步骤 1</span>
                <h3 className="text-sm font-medium text-ink">上传真人视频</h3>
                <span className="ml-auto text-[11px] text-muted">2–60 秒 · 最长边 ≥480p · ≤100 MB</span>
              </div>

              {video ? (
                <div className="flex items-start gap-4 rounded-[12px] border border-line bg-canvas/70 p-3">
                  <video
                    className="h-[104px] w-[78px] shrink-0 rounded-lg bg-black object-cover"
                    muted
                    playsInline
                    src={video.url}
                  />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">{video.file.name}</p>
                    <p className="mt-1 text-xs text-muted">
                      {seconds(video.durationMs)} · {(video.file.size / 1024 / 1024).toFixed(1)} MB
                    </p>
                    <button
                      className="btn-ghost btn-sm mt-2"
                      onClick={() => {
                        if (video.url) URL.revokeObjectURL(video.url);
                        setVideo(null);
                        if (videoInput.current) videoInput.current.value = "";
                      }}
                      type="button"
                    >
                      重新上传
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  className="flex w-full flex-col items-center justify-center gap-1.5 rounded-[12px] border border-dashed border-line-strong bg-canvas/70 px-4 py-8 text-center transition-colors hover:border-brand/40 hover:bg-brand-soft/40 disabled:opacity-60"
                  disabled={uploadingVideo}
                  onClick={() => videoInput.current?.click()}
                  type="button"
                >
                  <span className="text-sm font-medium text-ink">
                    {uploadingVideo ? "正在上传视频…" : "点击选择一段真人出镜视频"}
                  </span>
                  <span className="text-xs text-muted">单人出镜、光线正常、正面看镜头效果最好</span>
                </button>
              )}
              <input
                accept="video/mp4,video/quicktime,video/webm"
                className="hidden"
                onChange={(event) => void pickVideo(event.target.files?.[0])}
                ref={videoInput}
                type="file"
              />
            </div>

            {/* 步骤 2：口播内容 */}
            <div>
              <div className="mb-3 flex items-baseline gap-2">
                <span className="text-[11px] font-medium tracking-wide text-muted">步骤 2</span>
                <h3 className="text-sm font-medium text-ink">口播内容</h3>
                <span className="ml-auto text-[11px] text-muted">
                  {scriptSupported ? "文案或音频，二选一" : "上传一段录音，直接用它的声音"}
                </span>
              </div>

              <div className="mb-3 inline-flex rounded-full border border-line bg-white p-1 text-xs shadow-xs">
                {[
                  { key: "script" as const, label: "输入文案", disabled: !scriptSupported },
                  { key: "audio" as const, label: "上传音频", disabled: false },
                ].map((tab) => (
                  <button
                    className={
                      mode === tab.key
                        ? "rounded-full bg-brand px-3.5 py-1.5 font-medium text-white"
                        : tab.disabled
                          ? "cursor-not-allowed rounded-full px-3.5 py-1.5 text-muted/45"
                          : "rounded-full px-3.5 py-1.5 text-muted hover:text-ink"
                    }
                    disabled={tab.disabled}
                    key={tab.key}
                    onClick={() => setMode(tab.key)}
                    title={tab.disabled ? "这条工作流只接受音频，文案配音还没接上" : undefined}
                    type="button"
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              {!scriptSupported && (
                <p className="mb-3 text-[11px] leading-5 text-muted">
                  当前接的是 HeyGem 换声工作流：它只认音频，不认文字。文案转配音（TTS）接上后会自动出现「输入文案」。
                </p>
              )}

              {mode === "script" ? (
                <div>
                  <textarea
                    className="input resize-y"
                    maxLength={2000}
                    onChange={(event) => setScript(event.target.value)}
                    placeholder="把要说的话写成口语化的短句，比如：这把剃须刀三刀头贴合下巴，充一次能用一个月。"
                    rows={6}
                    value={script}
                  />
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-muted">
                    <span>{scriptReady ? "系统会自动配音并对口型" : "至少 10 个字"}</span>
                    <span>{script.trim().length} / 2000</span>
                  </div>
                </div>
              ) : (
                <div>
                  {audio ? (
                    <div className="flex items-center gap-3 rounded-[12px] border border-line bg-canvas/70 px-4 py-3">
                      <span className="text-sm">🎧</span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm text-ink">{audio.file.name}</p>
                        <p className="text-[11px] text-muted">
                          {(audio.file.size / 1024 / 1024).toFixed(2)} MB · 直接用这段人声对口型
                        </p>
                      </div>
                      <button
                        className="btn-ghost btn-sm"
                        onClick={() => {
                          setAudio(null);
                          if (audioInput.current) audioInput.current.value = "";
                        }}
                        type="button"
                      >
                        移除
                      </button>
                    </div>
                  ) : (
                    <button
                      className="w-full rounded-[12px] border border-dashed border-line-strong bg-canvas/70 px-4 py-6 text-sm text-muted transition-colors hover:border-brand/40 hover:bg-brand-soft/40 disabled:opacity-60"
                      disabled={uploadingAudio}
                      onClick={() => audioInput.current?.click()}
                      type="button"
                    >
                      {uploadingAudio ? "正在上传音频…" : "点击上传音频（MP3 / WAV / M4A / OGG，≤10 MB）"}
                    </button>
                  )}
                  <input
                    accept="audio/mpeg,audio/wav,audio/x-wav,audio/mp4,audio/ogg"
                    className="hidden"
                    onChange={(event) => void pickAudio(event.target.files?.[0])}
                    ref={audioInput}
                    type="file"
                  />
                </div>
              )}
            </div>

            {/* 步骤 3：画幅 */}
            <div>
              <div className="mb-3 flex items-baseline gap-2">
                <span className="text-[11px] font-medium tracking-wide text-muted">步骤 3</span>
                <h3 className="text-sm font-medium text-ink">输出画幅</h3>
              </div>
              <div className="flex gap-2">
                {RATIOS.map((item) => (
                  <button
                    className={
                      ratio === item.value
                        ? "flex flex-1 items-center gap-2.5 rounded-lg border border-brand bg-brand-soft px-3 py-2.5 text-left"
                        : "flex flex-1 items-center gap-2.5 rounded-lg border border-line px-3 py-2.5 text-left hover:border-line-strong"
                    }
                    key={item.value}
                    onClick={() => setRatio(item.value)}
                    type="button"
                  >
                    <span
                      className={`${item.box} shrink-0 rounded-[3px] border border-line-strong bg-white`}
                    />
                    <span>
                      <span className="block text-xs font-medium text-ink">{item.label}</span>
                      <span className="block text-[11px] text-muted">{item.value}</span>
                    </span>
                  </button>
                ))}
              </div>
            </div>

            {/* 授权 */}
            <label className="flex cursor-pointer items-start gap-2.5 rounded-xl bg-canvas p-3.5">
              <input
                checked={consent}
                className="mt-0.5 h-4 w-4 shrink-0 accent-[#1f5b4c]"
                onChange={(event) => setConsent(event.target.checked)}
                type="checkbox"
              />
              <span className="text-xs leading-5 text-muted">
                我确认拥有这段视频中人物的<span className="text-ink">肖像使用授权</span>，也拥有所用音频的
                <span className="text-ink">声音使用授权</span>，并同意用它们生成口播视频。素材仅本人可见。
              </span>
            </label>

            {error && (
              <p aria-live="polite" className="notice-error">
                {error}
              </p>
            )}
            {message && (
              <p aria-live="polite" className="notice-success">
                {message}
              </p>
            )}

            <div className="flex items-center justify-between gap-4 border-t border-line pt-5">
              <p className="text-xs leading-5 text-muted">
                提交即扣 {COST} 点，没有产出成片自动原额退回；排队通常 1–3 分钟。
              </p>
              <button
                className="btn-primary shrink-0"
                disabled={!canSubmit}
                onClick={() => setConfirming(true)}
                type="button"
              >
                {busy ? "提交中…" : `生成口播视频 · ${COST} 点`}
              </button>
            </div>
          </div>
        </section>

        {/* 任务记录 */}
        <section className="card">
          <div className="card-head">
            <h2 className="card-title">我的口播视频</h2>
            <span className="text-xs text-muted">每 3 秒自动刷新</span>
          </div>
          {jobs.length === 0 ? (
            <p className="p-6 text-sm leading-6 text-muted">
              还没有任务。上传一段视频、写好口播稿，点生成就能在这里看到进度和成片。
            </p>
          ) : (
            <div className="divide-y divide-line">
              {jobs.map((job) => {
                const running = job.status === "queued" || job.status === "processing";
                const demo = job.status === "succeeded" && !job.result_url;
                return (
                  <article className="p-5" key={job.id}>
                    <div className="flex items-center justify-between gap-3">
                      <strong className="text-sm font-medium text-ink">任务 #{job.id}</strong>
                      <StatusChip status={job.status} demo={demo} />
                    </div>
                    <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted">
                      <span>
                        {job.input_data?.mode === "audio" ? "音频驱动" : "文案驱动"} ·{" "}
                        {job.input_data?.aspect_ratio ?? "9:16"}
                      </span>
                      <span>·</span>
                      <span>素材 {seconds(job.input_data?.video_duration_ms)}</span>
                    </p>
                    <p className="mt-2 line-clamp-2 text-sm leading-6 text-muted">{job.prompt}</p>

                    {running && (
                      <div className="mt-3">
                        <div className="h-1.5 overflow-hidden rounded-full bg-canvas-deep">
                          <div
                            className="h-full rounded-full bg-brand transition-all"
                            style={{ width: `${Math.max(6, Math.min(100, job.progress || 0))}%` }}
                          />
                        </div>
                        <p className="mt-1.5 text-[11px] text-muted">
                          {job.status === "queued" ? "排队中，马上开始" : `生成中 ${job.progress || 0}%`}
                        </p>
                      </div>
                    )}

                    {job.result_url && (
                      <div className="mt-3">
                        <video
                          className="w-full rounded-lg bg-black"
                          controls
                          playsInline
                          src={`/api/v1/avatar-jobs/${job.id}/video`}
                        />
                        <a
                          className="btn-ghost btn-sm mt-2 inline-flex"
                          download={`avatar-${job.id}.mp4`}
                          href={`/api/v1/avatar-jobs/${job.id}/video`}
                        >
                          下载视频
                        </a>
                      </div>
                    )}

                    {demo && (
                      <div className="notice-muted mt-3 text-xs leading-5">
                        <p className="font-medium text-ink">演示模式：本次没有产出可播放视频</p>
                        <p className="mt-1">
                          这条任务是演示模式下跑的：当时还没接真实的换声工作流，只验证了「上传 → 校验 → 队列 → 结算」这条链路。
                          {job.result?.demo_refunded
                            ? `因为没出片，${COST} 点已原额退回，没有扣你的点数。`
                            : "接入供应商后，成片会直接显示在这里。"}
                        </p>
                      </div>
                    )}

                    {job.status === "failed" && (
                      <div className="mt-3 rounded-[10px] border border-red-100 bg-red-50 px-3.5 py-3 text-xs leading-5 text-red-700">
                        <p>这次没有生成成功，{COST} 点已自动退回。</p>
                        <p className="mt-1 text-red-600/80">
                          {failureReason(job.error) ||
                            "常见原因：人脸不清晰、画面过暗、视频过短，或模型超时。"}
                        </p>
                        <button
                          className="mt-2 font-medium underline decoration-red-300 underline-offset-2"
                          disabled={busy}
                          onClick={() => void retry(job)}
                          type="button"
                        >
                          用同样的素材重试（再扣 {COST} 点，没出片再退）
                        </button>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* 扣费确认 */}
      {confirming && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/35 px-4 backdrop-blur-[2px]">
          <div className="w-full max-w-[380px] rounded-[16px] border border-line bg-white p-6 shadow-soft">
            <h3 className="text-base font-semibold text-ink">确认提交这条口播视频？</h3>
            <dl className="mt-4 space-y-2 text-xs leading-5 text-muted">
              <div className="flex justify-between gap-4">
                <dt>真人视频</dt>
                <dd className="truncate text-ink">{video?.file.name ?? "—"}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt>口播内容</dt>
                <dd className="text-ink">
                  {mode === "script" ? `文案 ${script.trim().length} 字` : audio?.file.name ?? "音频"}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt>输出画幅</dt>
                <dd className="text-ink">{ratio}</dd>
              </div>
              <div className="flex justify-between gap-4 border-t border-line pt-2">
                <dt>本次消耗</dt>
                <dd className="font-medium text-ink">{COST} 点</dd>
              </div>
            </dl>
            <p className="mt-3 text-[11px] leading-5 text-muted">
              提交后立即扣除 {COST} 点；没有产出成片（失败或演示模式）自动原额退回。
            </p>
            <div className="mt-5 flex gap-2">
              <button
                className="btn-ghost flex-1"
                disabled={busy}
                onClick={() => setConfirming(false)}
                type="button"
              >
                返回修改
              </button>
              <button
                className="btn-primary flex-1"
                disabled={busy}
                onClick={() => void submit(buildPayload())}
                type="button"
              >
                {busy ? "提交中…" : "确认生成"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
