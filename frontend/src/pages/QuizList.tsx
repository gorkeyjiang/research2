import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiGet } from "../api";
import { Card, Empty, ErrorBox, Loading, PageTitle, StatusBadge } from "../components";
import { formatDateTime, PAPER_STATUS } from "../constants";
import type { QuizListItem } from "../types";
import { Button } from "../ui";

export default function QuizList() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["quizzes"],
    queryFn: () => apiGet<QuizListItem[]>("/api/quizzes"),
  });

  return (
    <div className="space-y-4">
      <PageTitle
        title="周卷"
        subtitle="根据薄弱点自动组卷，可打印成 A4 或在线作答"
        right={
          <Link to="/quizzes/new">
            <Button>+ 新建周卷</Button>
          </Link>
        }
      />
      {isLoading ? (
        <Loading />
      ) : error ? (
        <ErrorBox error={error} />
      ) : !data || data.length === 0 ? (
        <Empty
          title="还没有周卷"
          hint="选择各学科题量，一键生成一份专属周卷。"
          action={
            <Link to="/quizzes/new">
              <Button>生成第一份周卷</Button>
            </Link>
          }
        />
      ) : (
        <ul className="space-y-2.5">
          {data.map((p) => (
            <li key={p.id}>
              <Link to={`/quizzes/${p.id}`}>
                <Card className="transition hover:border-blue-300 hover:shadow">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate font-medium text-slate-900">{p.title}</div>
                      <div className="mt-1 text-xs text-slate-500">
                        {p.week_start} ~ {p.week_end} · {p.item_count} 题 · 满分 {p.total_score} · 建议 {p.duration_min} 分钟
                      </div>
                      <div className="mt-1 text-xs text-slate-400">创建于 {formatDateTime(p.created_at)}</div>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1.5">
                      <StatusBadge status={p.status} label={PAPER_STATUS[p.status] ?? p.status} />
                      {p.attempt && <span className="text-xs font-medium text-blue-600">得分 {p.attempt.total_score}</span>}
                    </div>
                  </div>
                  {p.status === "error" && p.error_message && (
                    <div className="mt-2 text-xs text-red-600">{p.error_message}</div>
                  )}
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
