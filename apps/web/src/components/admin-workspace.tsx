"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { BrandMark } from "@/components/brand";
import { apiRequest as api } from "@/lib/http";

type Row = Record<string, unknown>;
type Tab = "overview" | "users" | "orders" | "ledger" | "jobs";

const TABS: { id: Tab; label: string; hint: string }[] = [
  { id: "overview", label: "运营总览", hint: "关键指标与最近动态" },
  { id: "users", label: "用户", hint: "账号与注册情况" },
  { id: "orders", label: "订单", hint: "充值订单与状态" },
  { id: "ledger", label: "点数流水", hint: "每一次加减点" },
  { id: "jobs", label: "任务", hint: "全站生成任务" },
];

const JOB_STATUS: Record<string, { label: string; cls: string }> = {
  queued: { label: "排队中", cls: "bg-[#f6ecd9] text-[#8a6528]" },
  processing: { label: "生成中", cls: "bg-[#eaf0ea] text-[#2f5c49]" },
  succeeded: { label: "已完成", cls: "bg-[#e6efe8] text-[#1f5c43]" },
  failed: { label: "失败", cls: "bg-[#faeae3] text-[#8c3b22]" },
};

const ORDER_STATUS: Record<string, { label: string; cls: string }> = {
  paid: { label: "已支付", cls: "bg-[#e6efe8] text-[#1f5c43]" },
  pending: { label: "待支付", cls: "bg-[#f6ecd9] text-[#8a6528]" },
  failed: { label: "支付失败", cls: "bg-[#faeae3] text-[#8c3b22]" },
};

const KIND_LABEL: Record<string, string> = {
  avatar: "数字人口播",
  product_page: "商品详情页",
  ai_app: "AI 应用",
  audio_analysis: "音频分析",
};

const REASON_LABEL: Record<string, string> = {
  purchase: "充值到账",
  signup_bonus: "注册赠送",
  avatar_run: "数字人口播扣点",
  product_page_run: "商品详情页扣点",
  ai_app_run: "AI 应用扣点",
  avatar_failure_refund: "口播失败退款",
  product_page_failure_refund: "详情页失败退款",
  ai_app_failure_refund: "AI 应用失败退款",
  ai_app_dispatch_failure_refund: "AI 应用未执行退款",
};

const errorText = (value: unknown) => {
  const text = String(value ?? "").trim();
  if (!text) return "—";
  if (text.includes("Task queue is unavailable")) return "任务队列不可用，点数已退回。";
  if (text.startsWith("Generation failed after bounded retries")) {
    const reason = text.split("Reason:")[1]?.trim();
    return reason ? `生成失败，点数已原额退回。原因：${reason}` : "生成失败，点数已原额退回。";
  }
  return text;
};

const asUtc = (value: unknown) => {  const text = String(value ?? "");
  if (!text) return "";
  return /[zZ]$|[+-]\d{2}:?\d{2}$/.test(text) ? text : `${text}Z`;
};

const fmtTime = (value: unknown, withYear = false) => {
  const raw = asUtc(value);
  if (!raw) return "—";
  const date = new Date(raw);
  if (Number.isNaN(date.getTime())) return "—";
  const pad = (part: number) => String(part).padStart(2, "0");
  const stamp = `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  return withYear ? `${date.getFullYear()}-${stamp}` : stamp;
};

const dayKey = (value: unknown) => {
  const raw = asUtc(value);
  if (!raw) return "";
  return new Date(raw).toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" });
};

const num = (value: unknown) => Number(value ?? 0) || 0;

function StatusPill({ map, value }: { map: Record<string, { label: string; cls: string }>; value: string }) {
  const item = map[value] ?? { label: value || "—", cls: "bg-canvas-deep text-muted" };
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ${item.cls}`}>
      {item.label}
    </span>
  );
}

function Empty({ text }: { text: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-14 text-center">
      <span className="flex h-10 w-10 items-center justify-center rounded-full border border-line bg-canvas text-muted">
        ·
      </span>
      <p className="text-[12.5px] text-muted">{text}</p>
    </div>
  );
}

export function AdminWorkspace({ account }: { account: string }) {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("overview");
  const [users, setUsers] = useState<Row[]>([]);
  const [orders, setOrders] = useState<Row[]>([]);
  const [ledger, setLedger] = useState<Row[]>([]);
  const [jobs, setJobs] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [u, o, l, j] = await Promise.all([
        api<{ items: Row[] }>("/api/v1/admin/users"),
        api<{ items: Row[] }>("/api/v1/admin/orders"),
        api<{ items: Row[] }>("/api/v1/admin/ledger"),
        api<{ items: Row[] }>("/api/v1/admin/jobs"),
      ]);
      setUsers(u.items);
      setOrders(o.items);
      setLedger(l.items);
      setJobs(j.items);
      setUpdatedAt(new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "后台数据加载失败。");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(true), 30000);
    return () => window.clearInterval(timer);
  }, [load]);

  async function logout() {
    setBusy(true);
    try {
      await fetch("/api/v1/auth/logout", { method: "POST" });
    } finally {
      router.replace("/admin/login");
      router.refresh();
    }
  }

  const stats = useMemo(() => {
    const succeeded = jobs.filter((job) => job.status === "succeeded").length;
    const failed = jobs.filter((job) => job.status === "failed").length;
    const running = jobs.filter((job) => job.status === "processing" || job.status === "queued").length;
    const spend = ledger.filter((row) => num(row.delta) < 0).reduce((sum, row) => sum + Math.abs(num(row.delta)), 0);
    const revenue = orders.filter((row) => row.status === "paid").reduce((sum, row) => sum + num(row.amount_cents), 0);
    const today = new Date().toLocaleDateString("zh-CN");
    const todayJobs = jobs.filter((job) => new Date(asUtc(job.created_at)).toLocaleDateString("zh-CN") === today);
    const successRate = succeeded + failed ? Math.round((succeeded / (succeeded + failed)) * 100) : 0;

    const days: { key: string; total: number; success: number }[] = [];
    for (let i = 6; i >= 0; i -= 1) {
      const date = new Date();
      date.setDate(date.getDate() - i);
      days.push({ key: date.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" }), total: 0, success: 0 });
    }
    jobs.forEach((job) => {
      const bucket = days.find((day) => day.key === dayKey(job.created_at));
      if (!bucket) return;
      bucket.total += 1;
      if (job.status === "succeeded") bucket.success += 1;
    });

    const spendByUser = new Map<number, { id: number; email: string; spent: number; jobs: number }>();
    users.forEach((user) => {
      spendByUser.set(num(user.id), { id: num(user.id), email: String(user.email), spent: 0, jobs: 0 });
    });
    ledger.forEach((row) => {
      const item = spendByUser.get(num(row.user_id));
      if (item && num(row.delta) < 0) item.spent += Math.abs(num(row.delta));
    });
    jobs.forEach((job) => {
      const item = spendByUser.get(num(job.user_id));
      if (item) item.jobs += 1;
    });

    return {
      succeeded,
      failed,
      running,
      spend,
      revenue,
      todayCount: todayJobs.length,
      successRate,
      days,
      topUsers: [...spendByUser.values()].sort((a, b) => b.spent - a.spent).slice(0, 5),
    };
  }, [jobs, ledger, orders, users]);

  const maxDay = Math.max(...stats.days.map((day) => day.total), 1);
  const donutTotal = Math.max(stats.succeeded + stats.failed + stats.running, 1);
  const successDeg = (stats.succeeded / donutTotal) * 360;
  const failDeg = (stats.failed / donutTotal) * 360;

  const emailOf = (id: unknown) =>
    String(users.find((user) => num(user.id) === num(id))?.email ?? `用户 #${String(id)}`);

  return (
    <div className="min-h-screen">
      <div className="mx-auto flex max-w-[1480px] gap-0 px-0 lg:gap-6 lg:px-6 lg:py-6">
        {/* 侧栏 */}
        <aside className="sticky top-6 z-20 hidden h-[calc(100vh-48px)] w-[236px] shrink-0 flex-col overflow-hidden rounded-[20px] border border-line/80 bg-surface/80 p-4 backdrop-blur-xl lg:flex">
          <div className="flex items-center gap-3 px-2 py-2">
            <BrandMark size="sm" />
            <span className="leading-tight">
              <span className="block font-display text-[17px] font-semibold tracking-tight text-ink">图语</span>
              <span className="block text-[11px] text-muted">运营控制台</span>
            </span>
          </div>

          <div className="mt-6 flex items-center justify-between px-2">
            <span className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted">导航</span>
            <span className="live-dot" />
          </div>

          <nav className="mt-2 space-y-1">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                data-active={tab === item.id}
                className="admin-nav-item w-full text-left"
                onClick={() => setTab(item.id)}
              >
                <NavIcon tab={item.id} />
                <span className="flex-1">{item.label}</span>
                <span className="text-[10px] tabular-nums opacity-60">
                  {item.id === "users"
                    ? users.length
                    : item.id === "orders"
                      ? orders.length
                      : item.id === "ledger"
                        ? ledger.length
                        : item.id === "jobs"
                          ? jobs.length
                          : ""}
                </span>
              </button>
            ))}
          </nav>

          <div className="mt-auto space-y-3">
            <a
              className="flex items-center justify-between rounded-[12px] border border-line bg-canvas/60 px-3 py-2 text-[11px] text-muted transition hover:border-brass/50 hover:text-ink"
              href="/dashboard"
              target="_blank"
              rel="noreferrer"
            >
              回到用户端
              <span aria-hidden>↗</span>
            </a>
            <div className="rounded-[12px] border border-line bg-canvas/80 p-3">
              <div className="flex items-center gap-2 text-[11px] font-medium text-ink">
                <span className="live-dot" />
                接口运行正常
              </div>
              <p className="mt-1 text-[10.5px] leading-5 text-muted">
                每 30 秒自动刷新 · {updatedAt ? `${updatedAt} 更新` : "加载中"}
              </p>
            </div>
            <div className="flex items-center gap-2 rounded-[12px] border border-line bg-surface px-3 py-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand text-[12px] font-medium text-canvas">
                A
              </span>
              <span className="min-w-0 flex-1 leading-tight">
                <span className="block truncate text-[12px] font-medium text-ink">{account}</span>
                <span className="block text-[10px] text-muted">超级管理员</span>
              </span>
              <button
                className="text-[11px] text-muted transition hover:text-ink"
                type="button"
                disabled={busy}
                onClick={() => void logout()}
              >
                退出
              </button>
            </div>
          </div>
        </aside>

        {/* 主区 */}
        <div className="min-w-0 flex-1 px-4 py-5 sm:px-6 lg:px-0 lg:py-0">
          <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 text-[11px] text-muted">
                <span>运营后台</span>
                <span className="text-line-strong">/</span>
                <span className="text-ink">{TABS.find((item) => item.id === tab)?.label}</span>
              </div>
              <h1 className="mt-2 font-display text-[30px] font-semibold leading-tight tracking-tight text-ink sm:text-[34px]">
                {tab === "overview" ? "运营总览" : TABS.find((item) => item.id === tab)?.label}
              </h1>
              <p className="mt-1 text-[12.5px] text-muted">
                {TABS.find((item) => item.id === tab)?.hint}　·　数据来自本站数据库，只读视图
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className="hidden items-center gap-2 rounded-full border border-line bg-surface/80 px-3 py-1.5 text-[11px] text-muted sm:inline-flex">
                <span className="live-dot" />
                {updatedAt ? `${updatedAt} 已同步` : "首次加载"}
              </span>
              <button
                className="btn-ghost btn-sm"
                type="button"
                disabled={loading}
                onClick={() => void load()}
              >
                {loading ? "同步中…" : "刷新数据"}
              </button>
            </div>
          </header>

          {/* 移动端 tab */}
          <div className="mb-5 -mx-1 flex gap-2 overflow-x-auto px-1 pb-1 lg:hidden">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`shrink-0 rounded-full border px-3.5 py-1.5 text-[12px] transition ${
                  tab === item.id ? "border-ink bg-ink text-canvas" : "border-line-strong bg-surface text-muted"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {error && <p className="notice-error mb-4">{error}</p>}

          {loading && users.length === 0 ? (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 8 }).map((_, index) => (
                <div className="skeleton h-28" key={index} />
              ))}
            </div>
          ) : tab === "overview" ? (
            <div className="space-y-5">
              <section className="hero-band reveal relative px-6 py-7 sm:px-8">
                <div className="relative z-10 flex flex-wrap items-end justify-between gap-6">
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-canvas/60">
                      TUYU · OPERATIONS
                    </p>
                    <h2 className="mt-2 font-display text-[26px] font-semibold leading-snug text-canvas sm:text-[30px]">
                      今天全站跑了 {stats.todayCount} 条任务，成功率 {stats.successRate}%。
                    </h2>
                    <p className="mt-2 max-w-xl text-[12.5px] leading-6 text-canvas/70">
                      生成、扣点、退款都在同一条链路里。下面的数字每 30 秒同步一次，点「刷新数据」可以立即拉取。
                    </p>
                  </div>
                  <div className="flex gap-6 text-canvas/85">
                    <div>
                      <p className="text-[10px] uppercase tracking-[0.16em] text-canvas/50">累计用户</p>
                      <p className="mt-1 font-display text-[26px] leading-none">{users.length}</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-[0.16em] text-canvas/50">累计任务</p>
                      <p className="mt-1 font-display text-[26px] leading-none">{jobs.length}</p>
                    </div>
                    <div>
                      <p className="text-[10px] uppercase tracking-[0.16em] text-canvas/50">充值收入</p>
                      <p className="mt-1 font-display text-[26px] leading-none">
                        ¥{(stats.revenue / 100).toFixed(0)}
                      </p>
                    </div>
                  </div>
                </div>
                <span className="pointer-events-none absolute -right-10 -top-16 h-56 w-56 rounded-full bg-brass/20 blur-3xl float-slow" />
              </section>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Kpi label="总用户" value={String(users.length)} hint={`已注册账号 · 今日 +${users.filter((u) => new Date(asUtc(u.created_at)).toLocaleDateString("zh-CN") === new Date().toLocaleDateString("zh-CN")).length}`} tone="brand" />
                <Kpi label="今日任务" value={String(stats.todayCount)} hint={`累计 ${jobs.length} 条 · 进行中 ${stats.running}`} tone="brass" />
                <Kpi label="生成成功率" value={`${stats.successRate}%`} hint={`成功 ${stats.succeeded} · 失败 ${stats.failed}`} tone="green" />
                <Kpi label="累计消耗点数" value={stats.spend.toLocaleString("zh-CN")} hint={`充值 ¥${(stats.revenue / 100).toFixed(2)} · ${orders.length} 笔订单`} tone="ink" />
              </div>

              <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(300px,0.9fr)]">
                <section className="card overflow-hidden">
                  <div className="card-head">
                    <div>
                      <h2 className="card-title">近 7 天任务量</h2>
                      <p className="mt-1 text-[11px] text-muted">深色为总量，黄铜色为成功</p>
                    </div>
                    <span className="chip-outline">按天统计</span>
                  </div>
                  <div className="p-5 sm:p-6">
                    <div className="flex h-[190px] items-stretch gap-2 sm:gap-4">
                      {stats.days.map((day) => (
                        <div className="group flex h-full flex-1 flex-col items-center justify-end gap-2" key={day.key}>
                          <span className="text-[10px] tabular-nums text-muted opacity-0 transition group-hover:opacity-100">
                            {day.total}
                          </span>
                          <div className="relative flex min-h-0 w-full flex-1 items-end justify-center">
                            <div
                              className="w-full max-w-[34px] rounded-t-[6px] bg-[linear-gradient(180deg,#2b3a33,#1f4a3d)] transition-all duration-500 group-hover:brightness-110"
                              style={{ height: day.total ? `${Math.max((day.total / maxDay) * 100, 4)}%` : 0 }}
                            />
                            <div
                              className="absolute bottom-0 w-full max-w-[34px] rounded-t-[6px] bg-[linear-gradient(180deg,#c9a97f,#a9855a)] transition-all duration-500"
                              style={{ height: day.success ? `${Math.max((day.success / maxDay) * 100, 2)}%` : 0 }}
                            />
                          </div>
                          <span className="text-[10.5px] tabular-nums text-muted">{day.key}</span>
                        </div>
                      ))}
                    </div>
                    <div className="mt-4 flex items-center gap-4 border-t border-line pt-3 text-[11px] text-muted">
                      <span className="inline-flex items-center gap-1.5">
                        <span className="h-2 w-2 rounded-sm bg-brand" /> 总任务
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <span className="h-2 w-2 rounded-sm bg-brass" /> 成功
                      </span>
                      <span className="ml-auto">{stats.days.reduce((sum, day) => sum + day.total, 0)} 条</span>
                    </div>
                  </div>
                </section>

                <section className="card overflow-hidden">
                  <div className="card-head">
                    <h2 className="card-title">任务状态</h2>
                    <span className="chip-outline">实时</span>
                  </div>
                  <div className="flex items-center gap-5 p-5 sm:p-6">
                    <div
                      className="relative h-[132px] w-[132px] shrink-0 rounded-full"
                      style={{
                        background: `conic-gradient(#1f4a3d 0deg ${successDeg}deg, #a9855a ${successDeg}deg ${
                          successDeg + failDeg
                        }deg, #e6ddcf ${successDeg + failDeg}deg 360deg)`,
                      }}
                    >
                      <div className="absolute inset-[14px] flex flex-col items-center justify-center rounded-full bg-surface">
                        <span className="font-display text-[26px] leading-none text-ink">{jobs.length}</span>
                        <span className="mt-1 text-[10px] text-muted">总任务</span>
                      </div>
                    </div>
                    <div className="min-w-0 flex-1 space-y-3 text-[12px]">
                      <Legend color="#1f4a3d" label="成功" value={stats.succeeded} />
                      <Legend color="#a9855a" label="失败" value={stats.failed} />
                      <Legend color="#e6ddcf" label="进行中" value={stats.running} />
                    </div>
                  </div>
                </section>
              </div>

              <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(300px,0.9fr)]">
                <section className="card overflow-hidden">
                  <div className="card-head">
                    <h2 className="card-title">最近任务</h2>
                    <button className="text-xs text-brass hover:underline" type="button" onClick={() => setTab("jobs")}>
                      查看全部
                    </button>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>任务</th>
                          <th>类型</th>
                          <th>用户</th>
                          <th>状态</th>
                          <th className="text-right">点数</th>
                          <th className="text-right">时间</th>
                        </tr>
                      </thead>
                      <tbody>
                        {jobs.slice(0, 6).map((job) => (
                          <tr key={String(job.id)}>
                            <td className="font-medium">#{String(job.id)}</td>
                            <td className="text-muted">{KIND_LABEL[String(job.kind)] ?? String(job.kind)}</td>
                            <td className="max-w-[180px] truncate text-muted">{emailOf(job.user_id)}</td>
                            <td>
                              <StatusPill map={JOB_STATUS} value={String(job.status)} />
                            </td>
                            <td className="text-right tabular-nums">{num(job.credits_charged)}</td>
                            <td className="text-right text-[11.5px] tabular-nums text-muted">
                              {fmtTime(job.created_at, true)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {jobs.length === 0 && <Empty text="还没有任何任务。" />}
                  </div>
                </section>

                <section className="card overflow-hidden">
                  <div className="card-head">
                    <h2 className="card-title">用户消耗排行</h2>
                    <span className="chip-outline">累计</span>
                  </div>
                  <div className="divide-y divide-line/70">
                    {stats.topUsers.map((user, index) => (
                      <div className="flex items-center gap-3 px-5 py-3.5" key={user.id}>
                        <span
                          className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-medium ${
                            index === 0 ? "bg-brass text-white" : "bg-canvas-deep text-muted"
                          }`}
                        >
                          {index + 1}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[12.5px] font-medium text-ink">{user.email}</span>
                          <span className="block text-[10.5px] text-muted">{user.jobs} 条任务</span>
                        </span>
                        <span className="text-[12px] tabular-nums text-ink">{user.spent} 点</span>
                      </div>
                    ))}
                    {stats.topUsers.length === 0 && <Empty text="暂无消耗记录。" />}
                  </div>
                </section>
              </div>
            </div>
          ) : tab === "users" ? (
            <section className="card overflow-hidden reveal">
              <div className="card-head">
                <h2 className="card-title">用户列表</h2>
                <span className="text-xs text-muted">{users.length} 个账号</span>
              </div>
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>邮箱</th>
                      <th>角色</th>
                      <th>任务数</th>
                      <th>累计消耗</th>
                      <th>注册时间</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((user) => {
                      const spend = ledger
                        .filter((row) => num(row.user_id) === num(user.id) && num(row.delta) < 0)
                        .reduce((sum, row) => sum + Math.abs(num(row.delta)), 0);
                      return (
                        <tr key={String(user.id)}>
                          <td className="text-muted">#{String(user.id)}</td>
                          <td className="font-medium">{String(user.email)}</td>
                          <td>
                            <span
                              className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] ${
                                user.role === "admin" ? "bg-brand-soft text-brand" : "bg-canvas-deep text-muted"
                              }`}
                            >
                              {user.role === "admin" ? "管理员" : "普通用户"}
                            </span>
                          </td>
                          <td className="tabular-nums">{jobs.filter((job) => num(job.user_id) === num(user.id)).length}</td>
                          <td className="tabular-nums">{spend} 点</td>
                          <td className="text-[11.5px] text-muted">{fmtTime(user.created_at, true)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                {users.length === 0 && <Empty text="还没有注册用户。" />}
              </div>
            </section>
          ) : tab === "orders" ? (
            <section className="card overflow-hidden reveal">
              <div className="card-head">
                <h2 className="card-title">充值订单</h2>
                <span className="text-xs text-muted">
                  {orders.length} 笔 · 已付 ¥
                  {(orders.filter((o) => o.status === "paid").reduce((s, o) => s + num(o.amount_cents), 0) / 100).toFixed(2)}
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th>订单号</th>
                      <th>用户</th>
                      <th>套餐</th>
                      <th>点数</th>
                      <th>金额</th>
                      <th>状态</th>
                      <th>时间</th>
                    </tr>
                  </thead>
                  <tbody>
                    {orders.map((order) => (
                      <tr key={String(order.id)}>
                        <td className="font-medium">#{String(order.id)}</td>
                        <td className="max-w-[200px] truncate text-muted">{emailOf(order.user_id)}</td>
                        <td>{String(order.package_id)}</td>
                        <td className="tabular-nums">{num(order.credits)}</td>
                        <td className="tabular-nums">¥{(num(order.amount_cents) / 100).toFixed(2)}</td>
                        <td>
                          <StatusPill map={ORDER_STATUS} value={String(order.status)} />
                        </td>
                        <td className="text-[11.5px] text-muted">{fmtTime(order.created_at, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {orders.length === 0 && <Empty text="还没有充值订单。" />}
              </div>
            </section>
          ) : tab === "ledger" ? (
            <section className="card overflow-hidden reveal">
              <div className="card-head">
                <h2 className="card-title">点数流水</h2>
                <span className="text-xs text-muted">{ledger.length} 条变动</span>
              </div>
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th>流水号</th>
                      <th>用户</th>
                      <th>原因</th>
                      <th className="text-right">变动</th>
                      <th>时间</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ledger.map((entry) => {
                      const delta = num(entry.delta);
                      return (
                        <tr key={String(entry.id)}>
                          <td className="text-muted">#{String(entry.id)}</td>
                          <td className="max-w-[220px] truncate">{emailOf(entry.user_id)}</td>
                          <td className="text-muted">{REASON_LABEL[String(entry.reason)] ?? String(entry.reason)}</td>
                          <td
                            className={`text-right tabular-nums font-medium ${delta > 0 ? "text-brand" : "text-ink"}`}
                          >
                            {delta > 0 ? "+" : ""}
                            {delta}
                          </td>
                          <td className="text-[11.5px] text-muted">{fmtTime(entry.created_at, true)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                {ledger.length === 0 && <Empty text="还没有点数变动。" />}
              </div>
            </section>
          ) : (
            <section className="card overflow-hidden reveal">
              <div className="card-head">
                <h2 className="card-title">全站任务</h2>
                <span className="text-xs text-muted">{jobs.length} 条</span>
              </div>
              <div className="overflow-x-auto">
                <table className="table">
                  <thead>
                    <tr>
                      <th>任务</th>
                      <th>类型</th>
                      <th>用户</th>
                      <th>状态</th>
                      <th>进度</th>
                      <th className="text-right">点数</th>
                      <th>时间</th>
                      <th>备注</th>
                    </tr>
                  </thead>
                  <tbody>
                    {jobs.map((job) => (
                      <tr key={String(job.id)}>
                        <td className="font-medium">#{String(job.id)}</td>
                        <td className="text-muted">{KIND_LABEL[String(job.kind)] ?? String(job.kind)}</td>
                        <td className="max-w-[180px] truncate text-muted">{emailOf(job.user_id)}</td>
                        <td>
                          <StatusPill map={JOB_STATUS} value={String(job.status)} />
                        </td>
                        <td className="w-[110px]">
                          <div className="flex items-center gap-2">
                            <div className="h-1 w-14 overflow-hidden rounded-full bg-line">
                              <div
                                className="h-full bg-brass"
                                style={{ width: `${Math.min(num(job.progress), 100)}%` }}
                              />
                            </div>
                            <span className="text-[10.5px] tabular-nums text-muted">{num(job.progress)}%</span>
                          </div>
                        </td>
                        <td className="text-right tabular-nums">{num(job.credits_charged)}</td>
                        <td className="text-[11.5px] text-muted">{fmtTime(job.created_at, true)}</td>
                        <td className="max-w-[220px] truncate text-[11px] text-muted">{errorText(job.error)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {jobs.length === 0 && <Empty text="还没有任务记录。" />}
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}

function Kpi({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: string;
  hint: string;
  tone: "brand" | "brass" | "green" | "ink";
}) {
  const bar = { brand: "admin-bar", brass: "admin-bar-brass", green: "admin-bar", ink: "bg-ink/80" }[tone];
  return (
    <div className="admin-tile reveal-2">
      <span className={`absolute left-0 top-4 h-8 w-[3px] rounded-r ${bar}`} />
      <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">{label}</p>
      <p className="mt-2 font-display text-[30px] leading-none tracking-tight text-ink">{value}</p>
      <p className="mt-2 text-[11px] leading-5 text-muted">{hint}</p>
    </div>
  );
}

function Legend({ color, label, value }: { color: string; label: string; value: number }) {
  return (
    <div className="flex items-center gap-2">
      <span className="h-2 w-2 rounded-sm" style={{ background: color }} />
      <span className="flex-1 text-muted">{label}</span>
      <span className="tabular-nums text-ink">{value}</span>
    </div>
  );
}

function NavIcon({ tab }: { tab: Tab }) {
  const common = { width: 15, height: 15, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6 };
  if (tab === "overview")
    return (
      <svg {...common}>
        <rect x="3" y="3" width="7" height="7" rx="1.5" />
        <rect x="14" y="3" width="7" height="7" rx="1.5" />
        <rect x="3" y="14" width="7" height="7" rx="1.5" />
        <rect x="14" y="14" width="7" height="7" rx="1.5" />
      </svg>
    );
  if (tab === "users")
    return (
      <svg {...common}>
        <circle cx="9" cy="8" r="3.2" />
        <path d="M3.5 20c.6-3.4 2.8-5 5.5-5s4.9 1.6 5.5 5" />
        <path d="M16 5.5a3 3 0 0 1 0 5.8M17.5 20c-.2-2.4-.9-4-2-5" />
      </svg>
    );
  if (tab === "orders")
    return (
      <svg {...common}>
        <path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3z" />
        <path d="M9 8h6M9 12h6" />
      </svg>
    );
  if (tab === "ledger")
    return (
      <svg {...common}>
        <path d="M4 5h16M4 12h16M4 19h10" />
        <circle cx="18" cy="19" r="2.2" />
      </svg>
    );
  return (
    <svg {...common}>
      <path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" />
      <circle cx="12" cy="12" r="4" />
    </svg>
  );
}
