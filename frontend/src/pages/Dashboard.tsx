import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiGet } from "../api";
import { Card, cx, DemoBanner, ErrorBox, InlineMath, StatusBadge, SubjectBadge } from "../components";
import { formatDate, PAPER_STATUS, SUBJECT_BAR, SUBJECT_KEYS } from "../constants";
import type { DashboardData } from "../types";
import { Button, Empty, Loading } from "../ui";

function StatCard({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <Card className="p-3.5">
      <div className="text-xs text-slate-500">{label}</div>
      <div className={cx("mt-1 text-2xl font-bold", accent ?? "text-slate-900")}>{value}</div>
    </Card>
  );
}

export default function Dashboard() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiGet<DashboardData>("/api/dashboard"),
  });

  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;

  const statusCounts = data.by_status || {};
  const maxSubject = Math.max(1, ...SUBJECT_KEYS.map((key) => data.by_subject[key] ?? 0));

  return (
    <div className="space-y-4">
      {data.llm_provider === "fake" && <DemoBanner />}

      <div className="flex items-end justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-slate-900">你好，{data.student.name} 👋</h1>
          <p className="mt-1 text-sm text-slate-500">
            {data.date}
            {data.student.grade ? ` · ${data.student.grade}` : ""}
          </p>
        </div>
        <Link to="/mistakes/new">
          <Button>+ 录入错题</Button>
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label="错题总数" value={data.total} />
        <StatCard label="本周新增" value={data.this_week} />
        <StatCard label="待复习" value={statusCounts.open ?? 0} accent="text-amber-600" />
        <StatCard label="已掌握" value={statusCounts.mastered ?? 0} accent="text-emerald-600" />
      </div>

      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">按学科</h2>
          <Link to="/mistakes" className="text-sm text-blue-600">
            查看全部
          </Link>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {SUBJECT_KEYS.map((key) => {
            const count = data.by_subject[key] ?? 0;
            return (
              <Link
                key={key}
                to={`/mistakes?subject=${key}`}
                className="rounded-xl border border-slate-200 p-3 transition hover:border-blue-300 hover:bg-blue-50/40"
              >
                <div className="flex items-center justify-between">
                  <SubjectBadge subject={key} />
                  <span className="text-lg font-bold text-slate-900">{count}</span>
                </div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={cx("h-full rounded-full", SUBJECT_BAR[key])}
                    style={{ width: `${Math.round((count / maxSubject) * 100)}%` }}
                  />
                </div>
              </Link>
            );
          })}
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">最需加强的知识点</h2>
            <Link to="/weakness" className="text-sm text-blue-600">
              薄弱点分析
            </Link>
          </div>
          {data.top_weak.length === 0 ? (
            <p className="py-2 text-sm text-slate-500">还没有足够的数据，先录入几道错题吧。</p>
          ) : (
            <ul className="space-y-2.5">
              {data.top_weak.slice(0, 5).map((w) => (
                <li key={`${w.subject}-${w.kp_id}`} className="flex items-center gap-2.5">
                  <SubjectBadge subject={w.subject} />
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-800">{w.name}</span>
                  <span className="shrink-0 text-xs text-slate-500">错 {w.mistake_count} 道</span>
                  <div className="h-1.5 w-14 shrink-0 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={cx("h-full rounded-full", SUBJECT_BAR[w.subject])}
                      style={{ width: `${w.score}%` }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">最近录入</h2>
            <Link to="/mistakes" className="text-sm text-blue-600">
              错题本
            </Link>
          </div>
          {data.recent_mistakes.length === 0 ? (
            <p className="py-2 text-sm text-slate-500">还没有错题。拍照或输入题目，开始建立错题本。</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.recent_mistakes.map((m) => (
                <li key={m.id}>
                  <Link to={`/mistakes/${m.id}`} className="flex items-start gap-2.5 py-2.5 hover:bg-slate-50">
                    <SubjectBadge subject={m.subject} />
                    <div className="min-w-0 flex-1">
                      <div className="line-clamp-2 text-sm text-slate-800">
                        {m.question_text ? <InlineMath text={m.question_text} /> : "（图片题目）"}
                      </div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
                        <span>{formatDate(m.occurred_on)}</span>
                        <StatusBadge status={m.status} />
                      </div>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">最新周卷</h2>
          <Link to="/quizzes" className="text-sm text-blue-600">
            全部周卷
          </Link>
        </div>
        {data.latest_paper ? (
          <Link
            to={`/quizzes/${data.latest_paper.id}`}
            className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 transition hover:bg-slate-50"
          >
            <div>
              <div className="font-medium text-slate-800">{data.latest_paper.title}</div>
              <div className="mt-0.5 text-xs text-slate-500">
                {formatDate(data.latest_paper.created_at)} · 满分 {data.latest_paper.total_score}
              </div>
            </div>
            <StatusBadge
              status={data.latest_paper.status}
              label={PAPER_STATUS[data.latest_paper.status] ?? data.latest_paper.status}
            />
          </Link>
        ) : (
          <Empty
            title="还没有周卷"
            hint="根据错题薄弱点自动生成一份周卷，支持打印成 A4 或在线作答。"
            action={
              <Link to="/quizzes/new">
                <Button>生成周卷</Button>
              </Link>
            }
          />
        )}
      </Card>
    </div>
  );
}
