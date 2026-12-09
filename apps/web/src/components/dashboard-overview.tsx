"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { apiRequest as api } from "@/lib/http";
import { jobStatusLabel, kindLabel } from "@/lib/i18n";

type Job = {
  id: number;
  kind: string;
  status: string;
  progress?: number;
  created_at?: string;
  credits_charged?: number;
};

type Stats = {
  balance: number;
  jobs_total: number;
  jobs_week: number;
  success_rate: number;
  pages_total: number;
  products_total: number;
  avatar_jobs: number;
  recent_jobs: Job[];
};

const QUICK_LINKS = [
  { href: "/products", label: "生成商品详情页", note: "选模板 · 10 点/页" },
  { href: "/catalog", label: "管理商品库", note: "一次录入，反复复用" },
  { href: "/assets", label: "整理素材库", note: "图片 / 视频 / 音频" },
  { href: "/billing", label: "充值点数", note: "三档套餐" },
];

const STATUS_STYLE: Record<string, string> = {
  succeeded: "bg-brand-soft text-brand",
  processing: "bg-brass-soft text-brass",
  queued: "bg-canvas text-muted",
  failed: "bg-[#fbeee8] text-[#8c3b22]",
  cancelled: "bg-canvas text-muted",
};

function when(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}

export function DashboardOverview({ email }: { email: string }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Stats>("/api/v1/stats/overview")
      .then(setStats)
      .catch((caught) => setError(caught instanceof Error ? caught.message : "统计数据加载失败。"));
  }, []);

  const kpis = [
    { label: "近 7 天任务", value: stats ? String(stats.jobs_week) : "—", note: `累计 ${stats?.jobs_total ?? 0} 个` },
    { label: "生成成功率", value: stats ? `${stats.success_rate}%` : "—", note: "已结束任务口径" },
    { label: "商品详情页", value: stats ? String(stats.pages_total) : "—", note: "可编辑、可导出" },
    { label: "商品库", value: stats ? String(stats.products_total) : "—", note: "已归档的不计入" },
  ];

  return (
    <div>
      <section className="hero-band px-6 py-8 sm:px-10 sm:py-10">
        <div className="relative z-10 flex flex-wrap items-start justify-between gap-8">
          <div className="max-w-xl">
            <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-brass-soft/80">TUYU · 电商内容工作台</p>
            <h1 className="mt-4 font-display text-[30px] font-semibold leading-[1.18] tracking-[-0.01em] text-canvas sm:text-[40px]">
              把商品讲清楚，
              <br />
              剩下的交给图语。
            </h1>
            <p className="mt-4 max-w-md text-[13.5px] leading-7 text-canvas/70">
              上传商品图，AI 识别可见特征后生成可编辑、可导出的详情页；需要真人出镜时，再用数字人口播把同一套卖点讲成视频。
            </p>
            <div className="mt-6 flex flex-wrap gap-2.5">
              <Link className="btn bg-canvas px-4 py-2.5 text-sm font-medium text-ink hover:bg-white" href="/products">
                开始生成详情页
              </Link>
              <Link
                className="btn border border-canvas/25 px-4 py-2.5 text-sm font-medium text-canvas/85 hover:border-canvas/50 hover:text-canvas"
                href="/avatar"
              >
                做一条口播视频
              </Link>
            </div>
          </div>

          <div className="min-w-[220px] rounded-[16px] border border-canvas/15 bg-canvas/[0.06] px-6 py-5 backdrop-blur-sm">
            <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-canvas/55">可用点数</p>
            <p className="mt-2 font-display text-[42px] leading-none text-canvas">{stats ? stats.balance : "—"}</p>
            <p className="mt-3 text-[11.5px] leading-5 text-canvas/55">
              详情页 10 点/页 · 数字人 20 点/条
              <br />
              失败自动原额退回
            </p>
            <p className="mt-4 truncate text-[11px] text-canvas/40">{email}</p>
          </div>
        </div>
      </section>

      {error && <p className="notice-error mt-5">{error}</p>}

      <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((item) => (
          <div className="kpi" key={item.label}>
            <p className="kpi-label">{item.label}</p>
            <p className="stat-value mt-3">{item.value}</p>
            <p className="mt-2 text-[11.5px] text-muted">{item.note}</p>
          </div>
        ))}
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <section className="card">
          <div className="card-head">
            <div>
              <h2 className="card-title">最近任务</h2>
              <p className="mt-1 text-[11.5px] text-muted">最近 5 条，详细进度在对应的创作页查看。</p>
            </div>
            <Link className="text-xs font-medium text-brass hover:underline" href="/avatar">
              全部任务 →
            </Link>
          </div>
          {stats && stats.recent_jobs.length > 0 ? (
            <table className="table">
              <thead>
                <tr>
                  <th className="w-14">编号</th>
                  <th>类型</th>
                  <th>状态</th>
                  <th className="text-right">提交时间</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent_jobs.map((job) => (
                  <tr key={job.id}>
                    <td className="tabular-nums text-muted">#{job.id}</td>
                    <td className="text-[13px]">{kindLabel(job.kind)}</td>
                    <td>
                      <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ${STATUS_STYLE[job.status] ?? "bg-canvas text-muted"}`}>
                        {jobStatusLabel(job.status)}
                        {job.status === "processing" && typeof job.progress === "number" ? ` ${job.progress}%` : ""}
                      </span>
                    </td>
                    <td className="text-right text-[12px] tabular-nums text-muted">{when(job.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="px-6 py-10 text-center">
              <p className="font-display text-[17px] text-ink">还没有任务记录</p>
              <p className="mx-auto mt-2 max-w-sm text-[12.5px] leading-6 text-muted">
                从「商品详情页」上传一张商品图开始，生成成功后任务会出现在这里。
              </p>
              <Link className="btn-primary btn-sm mt-4" href="/products">
                去生成第一页
              </Link>
            </div>
          )}
        </section>

        <section className="card p-5 sm:p-6">
          <h2 className="card-title">快捷入口</h2>
          <div className="mt-4 grid gap-2.5">
            {QUICK_LINKS.map((link, index) => (
              <Link
                className="group flex items-center justify-between gap-3 rounded-[12px] border border-line bg-canvas/40 px-4 py-3 transition hover:border-brass/40 hover:bg-brass-soft/30"
                href={link.href}
                key={link.href}
              >
                <span className="min-w-0">
                  <span className="block text-[13.5px] font-medium text-ink">{link.label}</span>
                  <span className="mt-0.5 block text-[11.5px] text-muted">{link.note}</span>
                </span>
                <span className="flex items-center gap-2">
                  <span className="font-display text-[11px] tabular-nums text-muted/60">0{index + 1}</span>
                  <span className="text-muted transition group-hover:translate-x-0.5 group-hover:text-brass">→</span>
                </span>
              </Link>
            ))}
          </div>
          <div className="mt-5 rounded-[12px] border border-line bg-surface px-4 py-3">
            <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-muted">使用建议</p>
            <p className="mt-1.5 text-[12px] leading-6 text-muted">
              同一款商品先把资料存进「商品库」，之后换模板重新生成就不用再填一遍。
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}
