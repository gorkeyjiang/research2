import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiGet, apiPost, errorMessage } from "../api";
import { Card, cx, Empty, ErrorBox, Loading, PageTitle, SubjectTabs } from "../components";
import { formatDate, SUBJECT_BAR } from "../constants";
import type { WeaknessData } from "../types";
import { Button } from "../ui";
import { WeakPointsChart, WeeklyChart } from "../WeaknessCharts";

const DAY_OPTIONS = [7, 30, 90];

export default function Weakness() {
  const queryClient = useQueryClient();
  const [subject, setSubject] = useState("math");
  const [days, setDays] = useState(30);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const { data, isLoading, error } = useQuery({
    queryKey: ["weakness", days],
    queryFn: () => apiGet<WeaknessData>(`/api/weakness?days=${days}`),
  });
  const current = data?.subjects.find((s) => s.subject === subject);

  const refresh = async () => {
    setBusy(true);
    setMessage("");
    try {
      await apiPost("/api/weakness/refresh");
      await queryClient.invalidateQueries({ queryKey: ["weakness"] });
      setMessage("已计算并保存本次薄弱点快照");
    } catch (err) {
      setMessage(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const dayPicker = (
    <div className="flex gap-1.5">
      {DAY_OPTIONS.map((d) => (
        <button
          key={d}
          type="button"
          onClick={() => setDays(d)}
          className={cx(
            "rounded-full border px-2.5 py-1 text-xs transition",
            days === d ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200 bg-white text-slate-600",
          )}
        >
          近{d}天
        </button>
      ))}
    </div>
  );

  return (
    <div className="space-y-4">
      <PageTitle title="薄弱点分析" subtitle="权重 = 错题新鲜度 × 难度；重做答错加分、答对减分" right={dayPicker} />
      <SubjectTabs value={subject} onChange={setSubject} allowAll={false} />

      {isLoading ? (
        <Loading label="正在分析薄弱点…" />
      ) : error ? (
        <ErrorBox error={error} />
      ) : !current ? (
        <Empty title="暂无数据" />
      ) : (
        <>
          <Card className="space-y-2">
            <div className="text-sm leading-relaxed text-slate-700">{current.summary}</div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-slate-400">
                近{days}天错题 {current.mistake_count} 道 · 生成于 {formatDate(data?.generated_at)}
              </span>
              <div className="flex gap-2">
                <Link to={`/quizzes/new?subject=${subject}`}>
                  <Button variant="secondary">针对薄弱点出卷</Button>
                </Link>
                <Button variant="ghost" onClick={refresh} disabled={busy}>
                  {busy ? "计算中…" : "保存快照"}
                </Button>
              </div>
            </div>
            {message && <div className="text-xs text-slate-500">{message}</div>}
          </Card>

          {current.weak_points.length === 0 ? (
            <Empty
              title={`近${days}天「${current.subject_label}」还没有错题`}
              hint="录入错题后，这里会自动排序出最需要加强的知识点。"
              action={
                <Link to="/mistakes/new">
                  <Button>+ 录入错题</Button>
                </Link>
              }
            />
          ) : (
            <>
              <div className="grid gap-4 md:grid-cols-2">
                <Card>
                  <h2 className="mb-2 font-semibold text-slate-900">薄弱知识点（满分 100）</h2>
                  <WeakPointsChart points={current.weak_points} />
                </Card>
                <Card>
                  <h2 className="mb-2 font-semibold text-slate-900">近 8 周错题数量</h2>
                  <WeeklyChart data={current.weekly} />
                </Card>
              </div>

              <ul className="space-y-3">
                {current.weak_points.map((wp, index) => (
                  <li key={wp.kp_id}>
                    <Card className="space-y-2">
                      <div className="flex items-center gap-2">
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-600">
                          {index + 1}
                        </span>
                        <span className="min-w-0 flex-1 truncate font-medium text-slate-900">{wp.name}</span>
                        <span className="text-sm font-bold text-blue-600">{wp.score}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={cx("h-full rounded-full", SUBJECT_BAR[subject] ?? "bg-blue-500")}
                          style={{ width: `${Math.max(4, wp.score)}%` }}
                        />
                      </div>
                      <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
                        <span>错题 {wp.mistake_count} 道</span>
                        <span>重做又错 {wp.wrong_attempts} 次</span>
                        <span>重做做对 {wp.correct_attempts} 次</span>
                        {wp.last_wrong_at && <span>最近出错 {formatDate(wp.last_wrong_at)}</span>}
                      </div>
                      <p className="text-sm text-slate-600">{wp.suggestion}</p>
                      <div className="flex flex-wrap gap-2 pt-1">
                        <Link to={`/mistakes?subject=${subject}&kp_id=${wp.kp_id}`}>
                          <Button variant="secondary">查看相关错题</Button>
                        </Link>
                        <Link to={`/quizzes/new?subject=${subject}`}>
                          <Button variant="ghost">针对它出题</Button>
                        </Link>
                      </div>
                    </Card>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </div>
  );
}
