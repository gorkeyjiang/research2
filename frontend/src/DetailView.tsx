import { Card, InlineMath, Markdown, StatusBadge, SubjectBadge, Tag, cx } from "./components";
import { FORMATS, REASONS, formatDateTime } from "./constants";
import type { Mistake } from "./types";
import { Button, ImageList, Stars } from "./ui";

export function DetailView({
  mistake,
  busy,
  onAttempt,
}: {
  mistake: Mistake;
  busy: boolean;
  onAttempt: (result: "correct" | "partial" | "wrong") => void;
}) {
  const attemptLabel: Record<string, string> = { correct: "做对了", partial: "半对", wrong: "做错了" };
  const attemptStyle: Record<string, string> = {
    correct: "bg-emerald-100 text-emerald-800",
    partial: "bg-amber-100 text-amber-800",
    wrong: "bg-red-100 text-red-700",
  };
  return (
    <>
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <SubjectBadge subject={mistake.subject} />
          <StatusBadge status={mistake.status} />
          <Tag>{FORMATS[mistake.question_format] ?? mistake.question_format}</Tag>
          <Tag>{REASONS[mistake.error_reason] ?? mistake.error_reason}</Tag>
          <Stars value={mistake.difficulty} />
          <span className="ml-auto text-xs text-slate-400">
            {mistake.occurred_on} {mistake.source ? `· ${mistake.source}` : ""}
          </span>
        </div>

        <Markdown text={mistake.question_text || "（无题目文字，请查看下方图片）"} className="whitespace-pre-wrap" />

        {mistake.options.length > 0 && (
          <ul className="space-y-1 rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700">
            {mistake.options.map((opt, index) => (
              <li key={index}>
                <InlineMath text={opt} />
              </li>
            ))}
          </ul>
        )}

        <ImageList images={mistake.images} />

        <div className="grid gap-2 sm:grid-cols-2">
          <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2">
            <div className="text-xs font-medium text-red-600">我的答案</div>
            <div className="mt-0.5 whitespace-pre-wrap text-sm text-red-900">
              {mistake.student_answer ? <InlineMath text={mistake.student_answer} /> : "（未填写）"}
            </div>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2">
            <div className="text-xs font-medium text-emerald-700">正确答案</div>
            <div className="mt-0.5 whitespace-pre-wrap text-sm text-emerald-900">
              {mistake.correct_answer ? <InlineMath text={mistake.correct_answer} /> : "（未填写）"}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {mistake.knowledge_points.length === 0 && <span className="text-xs text-slate-400">未标注知识点</span>}
          {mistake.knowledge_points.map((kp) => (
            <Tag key={kp.id}>
              {kp.is_primary ? "★ " : ""}
              {kp.name}
            </Tag>
          ))}
        </div>

        {mistake.ai_summary && (
          <div className="rounded-xl bg-blue-50 px-3 py-2 text-sm text-blue-900">
            💡 <InlineMath text={mistake.ai_summary} />
          </div>
        )}
        <div className="text-xs text-slate-400">录入时间：{formatDateTime(mistake.created_at)}</div>
      </Card>

      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold text-slate-900">重做记录</h2>
          <span className="text-xs text-slate-400">连续做对 2 次会自动标记为「已掌握」</span>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" disabled={busy} onClick={() => onAttempt("correct")}>
            ✅ 做对了
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => onAttempt("partial")}>
            🟡 半对
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => onAttempt("wrong")}>
            ❌ 做错了
          </Button>
        </div>
        {mistake.attempts.length === 0 ? (
          <p className="text-sm text-slate-500">还没有重做记录。先遮住答案自己再做一遍，再点上面的按钮。</p>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {mistake.attempts.map((a) => (
              <li key={a.id} className="flex items-center gap-2 py-2">
                <span className={cx("rounded-full px-2 py-0.5 text-xs", attemptStyle[a.result] ?? "bg-slate-100")}>
                  {attemptLabel[a.result] ?? a.result}
                </span>
                <span className="min-w-0 flex-1 truncate text-slate-600">{a.student_answer || "—"}</span>
                <span className="shrink-0 text-xs text-slate-400">{formatDateTime(a.answered_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
