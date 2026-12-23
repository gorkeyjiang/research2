import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiPost, errorMessage } from "./api";
import { cx, InlineMath, Markdown, Tag } from "./components";
import { ORIGIN_BADGE, ORIGINS } from "./constants";
import type { QuizItem } from "./types";
import { Button } from "./ui";

export function QuizItemCard({ item, paperId }: { item: QuizItem; paperId: number }) {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [showAnswer, setShowAnswer] = useState(false);

  const regenerate = async () => {
    setBusy(true);
    setError("");
    try {
      await apiPost<QuizItem>(`/api/quizzes/${paperId}/items/${item.id}/regenerate`, { origin: "variant" });
      await queryClient.invalidateQueries({ queryKey: ["quiz", String(paperId)] });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="font-semibold text-slate-900">{item.order_no}.</span>
        <span
          className={cx(
            "rounded-full px-2 py-0.5 text-xs",
            ORIGIN_BADGE[item.origin] ?? "bg-slate-100 text-slate-600",
          )}
        >
          {ORIGINS[item.origin] ?? item.origin}
        </span>
        {item.kp_names.map((name) => (
          <Tag key={name}>{name}</Tag>
        ))}
        <span className="ml-auto text-xs text-slate-400">{item.score} 分</span>
      </div>

      <Markdown text={item.stem} className="whitespace-pre-wrap" />

      {item.options.length > 0 && (
        <ul className="mt-2 grid gap-1 rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700 sm:grid-cols-2">
          {item.options.map((opt, index) => (
            <li key={index}>
              <InlineMath text={opt} />
            </li>
          ))}
        </ul>
      )}

      {item.student_answer && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <span
            className={cx(
              "rounded-full px-2 py-0.5 text-xs font-medium",
              item.is_correct ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700",
            )}
          >
            {item.is_correct ? "✓ 答对" : "✗ 答错"} {item.ai_score ?? 0} 分
          </span>
          <span className="text-slate-600">作答：{item.student_answer}</span>
          {item.ai_feedback && <span className="text-xs text-slate-500">{item.ai_feedback}</span>}
        </div>
      )}

      {item.source_mistake_id && (
        <div className="mt-1 text-xs text-slate-400">来源错题 #{item.source_mistake_id}</div>
      )}
      {error && <div className="mt-2 text-xs text-red-600">{error}</div>}

      <div className="mt-2 flex flex-wrap items-center gap-1">
        <Button variant="ghost" className="px-2.5 py-1 text-xs" onClick={() => setShowAnswer((v) => !v)}>
          {showAnswer ? "收起答案" : "查看答案与解析"}
        </Button>
        <Button variant="ghost" className="px-2.5 py-1 text-xs" onClick={regenerate} disabled={busy}>
          {busy ? "换题中…" : "换一题"}
        </Button>
      </div>

      {showAnswer && (
        <div className="mt-2 space-y-1 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm">
          <div className="font-medium text-emerald-800">
            答案：{item.answer ? <InlineMath text={item.answer} /> : "（无）"}
          </div>
          {item.explanation_md && <Markdown text={item.explanation_md} />}
        </div>
      )}
    </div>
  );
}
