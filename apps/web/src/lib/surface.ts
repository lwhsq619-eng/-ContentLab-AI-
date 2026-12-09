import { headers } from "next/headers";

/** 管理员控制台只在管理员端口开放，普通端口访问 /admin 直接 404。 */
export const ADMIN_PORT = process.env.ADMIN_PORT ?? "3001";
/** 用户端端口，用于登录页上的端口切换。 */
export const USER_PORT = process.env.USER_PORT ?? "3000";

function portOf(host: string): string {
  return host.includes(":") ? host.slice(host.lastIndexOf(":") + 1) : "";
}

function hostnameOf(host: string): string {
  if (!host) return "localhost";
  if (host.startsWith("[")) return host.slice(0, host.indexOf("]") + 1);
  return host.includes(":") ? host.slice(0, host.lastIndexOf(":")) : host;
}

export async function isAdminSurface(): Promise<boolean> {
  return portOf((await headers()).get("host") ?? "") === ADMIN_PORT;
}

/** 另一端的绝对地址，登录页在用户端与管理端之间跳转用。 */
export async function surfaceHref(path: string, target: "user" | "admin"): Promise<string> {
  const requestHeaders = await headers();
  const hostname = hostnameOf(requestHeaders.get("host") ?? "");
  const proto = requestHeaders.get("x-forwarded-proto") ?? "http";
  const port = target === "admin" ? ADMIN_PORT : USER_PORT;
  return `${proto}://${hostname}:${port}${path}`;
}
