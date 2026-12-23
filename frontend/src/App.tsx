import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { UNAUTHORIZED_EVENT } from "./api";
import { fetchAuthStatus } from "./auth";
import { cx, ErrorBox, Loading } from "./components";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import MistakeDetail from "./pages/MistakeDetail";
import MistakeList from "./pages/MistakeList";
import MistakeNew from "./pages/MistakeNew";
import QuizDetail from "./pages/QuizDetail";
import QuizList from "./pages/QuizList";
import QuizNew from "./pages/QuizNew";
import QuizTake from "./pages/QuizTake";
import Settings from "./pages/Settings";
import Weakness from "./pages/Weakness";
import { Button } from "./ui";

const NAV = [
  { to: "/", label: "首页", icon: "🏠", end: true },
  { to: "/mistakes", label: "错题本", icon: "📚", end: false },
  { to: "/weakness", label: "薄弱点", icon: "📊", end: false },
  { to: "/quizzes", label: "周卷", icon: "📝", end: false },
  { to: "/settings", label: "设置", icon: "⚙️", end: false },
];

function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="no-print sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-4xl items-center justify-between px-4">
          <NavLink to="/" className="flex items-center gap-2 text-base font-bold text-slate-900">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-sm text-white shadow-sm">
              错
            </span>
            错题学习助手
          </NavLink>
          <nav className="hidden items-center gap-1 md:flex">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cx(
                    "rounded-lg px-3 py-1.5 text-sm font-medium transition",
                    isActive ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-slate-100",
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <NavLink
            to="/mistakes/new"
            className="hidden rounded-xl bg-blue-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm hover:bg-blue-700 md:inline-flex"
          >
            + 录入错题
          </NavLink>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl px-4 pb-28 pt-5 md:pb-12">{children}</main>

      <nav className="no-print pb-safe fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white/95 backdrop-blur md:hidden">
        <div className="mx-auto flex max-w-md items-stretch justify-around">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cx(
                  "flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] font-medium transition",
                  isActive ? "text-blue-600" : "text-slate-500",
                )
              }
            >
              <span className="text-lg leading-none">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}

/** 公网模式的登录闸门：未开启访问保护（默认）时直接放行，行为与以前一致。 */
function AuthGate({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<"loading" | "error" | "login" | "ready">("loading");
  const [error, setError] = useState<unknown>(null);

  const refresh = useCallback(async () => {
    try {
      const status = await fetchAuthStatus();
      setError(null);
      setState(status.auth_required && !status.authenticated ? "login" : "ready");
    } catch (err) {
      setError(err);
      setState("error");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const onUnauthorized = () => {
      queryClient.clear();
      setState("login");
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [queryClient]);

  if (state === "loading") {
    return (
      <div className="pt-24">
        <Loading label="正在检查访问权限…" />
      </div>
    );
  }

  if (state === "error") {
    return (
      <div className="mx-auto max-w-sm space-y-3 p-6">
        <ErrorBox error={error} />
        <Button onClick={() => void refresh()}>重试</Button>
      </div>
    );
  }

  if (state === "login") {
    return (
      <Login
        onSuccess={() => {
          queryClient.clear();
          setState("ready");
        }}
      />
    );
  }

  return <>{children}</>;
}

export default function App() {
  return (
    <AuthGate>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/mistakes" element={<MistakeList />} />
          <Route path="/mistakes/new" element={<MistakeNew />} />
          <Route path="/mistakes/:id" element={<MistakeDetail />} />
          <Route path="/weakness" element={<Weakness />} />
          <Route path="/quizzes" element={<QuizList />} />
          <Route path="/quizzes/new" element={<QuizNew />} />
          <Route path="/quizzes/:id" element={<QuizDetail />} />
          <Route path="/quizzes/:id/take" element={<QuizTake />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </AuthGate>
  );
}
