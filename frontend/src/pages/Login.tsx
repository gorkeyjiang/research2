import { useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api";
import { login } from "../auth";
import { Button, Field, inputClass } from "../ui";

export default function Login({ onSuccess }: { onSuccess: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!password.trim()) {
      setError("请输入访问密码");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await login(password.trim());
      onSuccess();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <form
        onSubmit={submit}
        className="w-full max-w-sm space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div className="flex items-center gap-2 text-base font-bold text-slate-900">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-sm text-white shadow-sm">
            错
          </span>
          错题学习助手
        </div>
        <p className="text-sm text-slate-500">本站已开启访问保护，请输入访问密码后继续。</p>
        <Field label="访问密码" hint=".env 里的 ACCESS_PASSWORD">
          <input
            className={inputClass}
            type="password"
            autoFocus
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="请输入访问密码"
          />
        </Field>
        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>
        )}
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? "验证中…" : "登录"}
        </Button>
      </form>
    </div>
  );
}
