// 后端请求封装（同源 /api；开发时由 Vite 代理到 127.0.0.1:8000）

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    const detail = data?.detail;
    if (typeof detail === "string") return detail;
    if (detail) return JSON.stringify(detail);
    return `${res.status} ${res.statusText}`;
  } catch {
    return `${res.status} ${res.statusText}`;
  }
}

/** 登录状态失效（公网模式未登录 / 会话过期）时派发的事件，由 App 里的 AuthGate 监听。 */
export const UNAUTHORIZED_EVENT = "mt-unauthorized";

function notifyUnauthorized(status: number): void {
  if (status === 401 && typeof window !== "undefined") {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
}

/** 统一的错误处理：401 时先通知弹出登录页，再抛出带后端 detail 的 ApiError。 */
async function ensureOk(res: Response): Promise<void> {
  if (res.ok) return;
  notifyUnauthorized(res.status);
  throw new ApiError(await parseError(res), res.status);
}

export async function apiGet<T>(url: string): Promise<T> {
  const res = await fetch(url);
  await ensureOk(res);
  return (await res.json()) as T;
}

export async function apiPost<T>(url: string, body?: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  await ensureOk(res);
  return (await res.json()) as T;
}

export async function apiPatch<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  await ensureOk(res);
  return (await res.json()) as T;
}

export async function apiDelete<T>(url: string): Promise<T> {
  const res = await fetch(url, { method: "DELETE" });
  await ensureOk(res);
  return (await res.json()) as T;
}

export async function apiUpload<T>(url: string, form: FormData): Promise<T> {
  const res = await fetch(url, { method: "POST", body: form });
  await ensureOk(res);
  return (await res.json()) as T;
}

/** 读取 POST + text/event-stream 的流式响应，逐段回调 delta 文本。 */
export async function streamSSE(url: string, body: unknown, onDelta: (text: string) => void): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  await ensureOk(res);
  if (!res.body) {
    throw new ApiError("响应没有内容，请稍后重试", res.status);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index = buffer.indexOf("\n\n");
    while (index !== -1) {
      const chunk = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const payload = line.slice(5).trim();
        if (payload === "[DONE]") return;
        let data: { delta?: string; error?: string };
        try {
          data = JSON.parse(payload);
        } catch {
          continue;
        }
        if (data.error) throw new Error(String(data.error));
        if (typeof data.delta === "string") onDelta(data.delta);
      }
      index = buffer.indexOf("\n\n");
    }
  }
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}
