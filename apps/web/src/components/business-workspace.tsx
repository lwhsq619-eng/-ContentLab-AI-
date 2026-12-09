"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { apiRequest as api } from "@/lib/http";
import { jobStatusLabel, ledgerReasonLabel, orderStatusLabel, packageLabel } from "@/lib/i18n";

type JsonRecord = Record<string, unknown>;

function ActionMessage({ message, error }: { message: string; error: string }) {
  if (error)
    return (
      <p aria-live="polite" className="notice-error">
        {error}
      </p>
    );
  if (message)
    return (
      <p aria-live="polite" className="notice-success">
        {message}
      </p>
    );
  return null;
}

function StatusChip({ status }: { status: string }) {
  const tone =
    status === "failed"
      ? "chip bg-red-50 text-red-700"
      : status === "succeeded"
        ? "chip"
        : "chip bg-amber-50 text-amber-700";
  return <span className={tone}>{jobStatusLabel(status)}</span>;
}

function PageHeading({ eyebrow, title, subtitle }: { eyebrow: string; title: string; subtitle: string }) {  return (
    <header className="mb-8">
      <p className="eyebrow">{eyebrow}</p>
      <h1 className="page-title">{title}</h1>
      <p className="page-sub">{subtitle}</p>
    </header>
  );
}

function TextArea({ label, ...props }: { label: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <label className="field">
      {label}
      <textarea {...props} className="input resize-y" />
    </label>
  );
}

function Select({
  label,
  options,
  ...props
}: { label: string; options: { value: string; label: string }[] } & React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <label className="field">
      {label}
      <select {...props} className="input">
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export function BillingWorkspace({ creditsOnly = false }: { creditsOnly?: boolean }) {
  const [packages, setPackages] = useState<JsonRecord[]>([]);
  const [orders, setOrders] = useState<JsonRecord[]>([]);
  const [ledger, setLedger] = useState<JsonRecord[]>([]);
  const [balance, setBalance] = useState<number | null>(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [pack, orderList, credit] = await Promise.all([
        api<{ items: JsonRecord[] }>("/api/v1/credits/packages"),
        api<{ items: JsonRecord[] }>("/api/v1/orders"),
        api<{ balance: number; ledger: JsonRecord[] }>("/api/v1/credits"),
      ]);
      setPackages(pack.items);
      setOrders(orderList.items);
      setBalance(credit.balance);
      setLedger(credit.ledger);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "账户信息加载失败。");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function purchase(packageId: string, outcome: "success" | "failure") {
    setBusy(packageId);
    setError("");
    setMessage("");
    try {
      const order = await api<JsonRecord>("/api/v1/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ package_id: packageId }),
      });
      const paid = await api<JsonRecord>(`/api/v1/orders/${String(order.id)}/mock-payment`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ outcome }),
      });
      setMessage(paid.status === "paid" ? "演示支付成功，点数已到账。" : "演示支付失败，未增加点数。");
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "支付未能完成。");
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <PageHeading
        eyebrow={creditsOnly ? "账号" : "充值与订单"}
        title={creditsOnly ? "点数与流水" : "订单与支付"}
        subtitle="支付由服务端模拟，不会真实扣款；只有服务端确认成功后才会增加点数。"
      />

      <section className="card mb-6 flex flex-wrap items-end justify-between gap-4 p-6">
        <div>
          <p className="text-xs text-muted">可用点数</p>
          <p className="mt-1 text-[34px] font-semibold leading-none tracking-tight text-ink">
            {balance ?? "—"}
            <span className="ml-1.5 text-sm font-normal text-muted">点</span>
          </p>
        </div>
        <span className="chip">演示结算</span>
      </section>

      <ActionMessage error={error} message={message} />

      {!creditsOnly && (
        <>
          <h2 className="mb-3 mt-8 text-[15px] font-semibold">点数套餐</h2>
          <div className="grid gap-4 md:grid-cols-3">
            {packages.map((item) => (
              <article className="card flex flex-col p-5" key={String(item.id)}>
                <p className="text-sm font-medium">{packageLabel(String(item.id))}</p>
                <p className="mt-3 text-2xl font-semibold tracking-tight">
                  {String(item.credits)}
                  <span className="ml-1 text-xs font-normal text-muted">点</span>
                </p>
                <p className="mt-1 text-xs text-muted">演示金额 ¥{(Number(item.amount_cents) / 100).toFixed(2)}</p>
                <div className="mt-5 flex gap-2 border-t border-line pt-4">
                  <button
                    className="btn-primary btn-sm flex-1"
                    disabled={!!busy}
                    onClick={() => purchase(String(item.id), "success")}
                    type="button"
                  >
                    {busy === item.id ? "处理中…" : "模拟支付成功"}
                  </button>
                  <button
                    className="btn-ghost btn-sm"
                    disabled={!!busy}
                    onClick={() => purchase(String(item.id), "failure")}
                    type="button"
                  >
                    模拟失败
                  </button>
                </div>
              </article>
            ))}
          </div>

          <h2 className="mb-3 mt-8 text-[15px] font-semibold">订单</h2>
          <div className="card overflow-x-auto">
            <table className="table">
              <thead>
                <tr>
                  <th>订单号</th>
                  <th>套餐</th>
                  <th>点数</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={String(order.id)}>
                    <td>#{String(order.id)}</td>
                    <td>{packageLabel(String(order.package_id))}</td>
                    <td>{String(order.credits)}</td>
                    <td>{orderStatusLabel(String(order.status))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {orders.length === 0 && <p className="p-6 text-sm text-muted">还没有订单。</p>}
          </div>
        </>
      )}

      <h2 className="mb-3 mt-8 text-[15px] font-semibold">点数流水</h2>
      <div className="card divide-y divide-line">
        {ledger.length === 0 ? (
          <p className="p-6 text-sm text-muted">还没有点数变动。</p>
        ) : (
          ledger.map((entry) => (
            <div className="flex items-center justify-between gap-4 px-6 py-4 text-sm" key={String(entry.id)}>
              <span className="text-muted">{ledgerReasonLabel(String(entry.reason))}</span>
              <strong className={Number(entry.delta) > 0 ? "font-medium text-brand" : "font-medium text-ink"}>
                {Number(entry.delta) > 0 ? "+" : ""}
                {String(entry.delta)}
              </strong>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export function ProfileWorkspace({ user }: { user: { id: number; email: string; created_at: string } }) {
  const rows = [
    { label: "账号", value: String(user.email) },
    { label: "账号 ID", value: String(user.id) },
    { label: "注册时间", value: new Date(String(user.created_at)).toLocaleString("zh-CN") },
  ];

  return (
    <div>
      <PageHeading eyebrow="账号" title="个人资料" subtitle="以下信息来自当前登录账号。" />
      <section className="card max-w-xl">
        <div className="card-head">
          <h2 className="card-title">账号信息</h2>
          <span className="chip">已登录</span>
        </div>
        <dl className="divide-y divide-line">
          {rows.map((row) => (
            <div className="flex items-center justify-between gap-6 px-6 py-4" key={row.label}>
              <dt className="text-sm text-muted">{row.label}</dt>
              <dd className="truncate text-sm font-medium text-ink">{row.value}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}

const ADMIN_SECTION_LABELS: Record<string, string> = {
  users: "用户",
  orders: "订单",
  ledger: "点数流水",
  jobs: "任务",
};

export function AdminWorkspace() {
  const [data, setData] = useState<Record<string, JsonRecord[]>>({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [users, orders, ledger, jobs] = await Promise.all([
        api<{ items: JsonRecord[] }>("/api/v1/admin/users"),
        api<{ items: JsonRecord[] }>("/api/v1/admin/orders"),
        api<{ items: JsonRecord[] }>("/api/v1/admin/ledger"),
        api<{ items: JsonRecord[] }>("/api/v1/admin/jobs"),
      ]);
      setData({ users: users.items, orders: orders.items, ledger: ledger.items, jobs: jobs.items });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "后台数据加载失败。");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <PageHeading
        eyebrow="管理后台"
        title="运营总览"
        subtitle="所有后台接口都会在服务端校验管理员权限，这里只读展示。"
      />

      <div className="flex items-center gap-3">
        <button className="btn-primary" disabled={loading} onClick={load} type="button">
          {loading ? "加载中…" : "加载后台数据"}
        </button>
        {Object.keys(data).length === 0 && <span className="text-xs text-muted">尚未加载</span>}
      </div>

      {error && (
        <p className="notice-error mt-4" role="alert">
          {error}
        </p>
      )}

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        {Object.entries(data).map(([name, rows]) => (
          <section className="card" key={name}>
            <div className="card-head">
              <h2 className="card-title">{ADMIN_SECTION_LABELS[name] ?? name}</h2>
              <span className="text-xs text-muted">{rows.length} 条</span>
            </div>
            <div className="max-h-80 space-y-2 overflow-auto p-4">
              {rows.length === 0 ? (
                <p className="text-sm text-muted">暂无记录。</p>
              ) : (
                rows.map((row, index) => (
                  <pre className="overflow-auto rounded-lg bg-canvas p-3 text-xs leading-5" key={index}>
                    {JSON.stringify(row, null, 2)}
                  </pre>
                ))
              )}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
