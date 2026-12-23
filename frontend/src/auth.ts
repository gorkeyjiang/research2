// 公网访问保护相关接口。PUBLIC_ACCESS 未开启时后端返回 auth_required=false，前端直接放行。
import { apiGet, apiPost } from "./api";

export type AuthStatus = {
  auth_required: boolean;
  authenticated: boolean;
  session_ttl_days?: number;
};

export async function fetchAuthStatus(): Promise<AuthStatus> {
  return apiGet<AuthStatus>("/api/auth/status");
}

export async function login(password: string): Promise<void> {
  await apiPost<{ ok: boolean }>("/api/auth/login", { password });
}

export async function logout(): Promise<void> {
  await apiPost<{ ok: boolean }>("/api/auth/logout");
}
