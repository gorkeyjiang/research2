import { useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiGet, apiPost, errorMessage } from "../api";
import { Card, cx, ErrorBox, InlineMath, Loading, Markdown, PageTitle } from "../components";
import { ORIGIN_BADGE, ORIGINS } from "../constants";
import type { QuizPaper, SubmitResult } from "../types";
import { Button, inputClass } from "../ui";

export default function QuizTake() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const startedAt = useRef(Date.now());
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<SubmitResult | null>(null);

  const { data: paper, isLoading, error: loadError } = useQuery({
    queryKey: ["quiz", id],
    queryFn: () => apiGet<QuizPaper>(`/api/quizzes/${id}`),
    enabled: Boolean(id),
  });

  const allItems = useMemo(() => (paper ? paper.sections.flatMap((s) => s.items) : []), [paper]);
  const answeredCount = allItems.filter((it) => (answers[String(it.id)] || "").trim()).length;

  const setAnswer = (itemId: number, value: string) => setAnswers((prev) => ({ ...prev, [String(itemId)]: value }));

  const submit = async () => {
    if (!paper) return;
    if (answeredCount < allItems.length && !window.confirm(`还有 ${allItems.length - answeredCount} 题没作答，确定提交吗？`)) return;
    setSubmitting(true);
    setError("");
    try {
      const resp = await apiPost<{ result: SubmitResult; paper: QuizPaper }>(`/api/quizzes/${paper.id}/submit`, { answers });
      setResult(resp.result);
      await queryClient.invalidateQueries({ queryKey: ["quiz", id] });
      await queryClient.invalidateQueries({ queryKey: ["quizzes"] });
      await queryClient.invalidateQueries({ queryKey: ["mistakes"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      await queryClient.invalidateQueries({ queryKey: ["weakness"] });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const elapsedMin = Math.max(0, Math.round((Date.now() - startedAt.current) / 60000));

  if (isLoading) return <Loading />;
  if (loadError || !paper) return <ErrorBox error={loadError || "试卷不存在"} />;
  if (allItems.length === 0) return <ErrorBox error="这份周卷还没有题目。" />;

  if (result) {
    const resultMap = new Map(result.results.map((r) => [r.item_id, r]));
    return (
      <div className="space-y-4">
        <PageTitle title={`${paper.title} · 批改结果`} subtitle={result.feedback} />
        <Card className="flex flex-wrap items-center justify-between gap-3 border-blue-200 bg-blue-50">
          <div>
            <div className="text-3xl font-bold text-blue-700">
              {result.total_score}
              <span className="text-base font-normal text-blue-500"> / {result.full_score}</span>
            </div>
            <div className="mt-1 text-sm text-blue-800">
              答对 {result.correct_count} / {result.results.length} 题
              {result.new_mistakes > 0 ? ` · 新错题已记入错题本 ${result.new_mistakes} 道` : ""}
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to={`/quizzes/${paper.id}`}>
              <Button variant="secondary">返回周卷</Button>
            </Link>
            <Link to="/mistakes">
              <Button>去错题本</Button>
            </Link>
          </div>
        </Card>

        {paper.sections.map((section) => (
          <section key={section.id} className="space-y-2.5">
            <h2 className="pt-1 text-base font-bold text-slate-900">{section.title}</h2>
            {section.items.map((item) => {
              const r = resultMap.get(item.id);
              return (
                <div key={item.id} className="rounded-xl border border-slate-200 bg-white p-3">
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">{item.order_no}.</span>
                    <span className={cx("rounded-full px-2 py-0.5 text-xs", ORIGIN_BADGE[item.origin] ?? "bg-slate-100")}>
                      {ORIGINS[item.origin] ?? item.origin}
                    </span>
                    <span className={cx("rounded-full px-2 py-0.5 text-xs font-medium", r?.is_correct ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700")}>
                      {r?.is_correct ? "✓ 答对" : "✗ 答错"} {r?.ai_score ?? 0}/{item.score} 分
                    </span>
                    {item.kp_names.map((name) => (
                      <span key={name} className="text-xs text-slate-400">
                        {name}
                      </span>
                    ))}
                  </div>
                  <Markdown text={item.stem} className="whitespace-pre-wrap" />
                  <div className="mt-2 space-y-1 text-sm">
                    <div className="text-slate-600">我的作答：{answers[String(item.id)] || "（未作答）"}</div>
                    <div className="text-emerald-700">
                      正确答案：<InlineMath text={r?.correct_answer || item.answer || "（无）"} />
                    </div>
                    {r?.ai_feedback && <div className="text-xs text-slate-500">评语：{r.ai_feedback}</div>}
                  </div>
                  {(r?.explanation_md || item.explanation_md) && (
                    <details className="mt-2 rounded-xl bg-slate-50 p-2">
                      <summary className="cursor-pointer text-sm font-medium text-blue-600">查看解析</summary>
                      <Markdown text={r?.explanation_md || item.explanation_md} className="mt-1" />
                    </details>
                  )}
                </div>
              );
            })}
          </section>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageTitle
        title={paper.title}
        subtitle={`建议用时 ${paper.duration_min} 分钟 · 满分 ${paper.total_score} 分 · 已作答 ${answeredCount}/${allItems.length}`}
        right={
          <Link to={`/quizzes/${paper.id}`}>
            <Button variant="secondary">返回</Button>
          </Link>
        }
      />
      {error && <ErrorBox error={error} />}

      {paper.sections.map((section) => (
        <section key={section.id} className="space-y-3">
          <h2 className="pt-1 text-base font-bold text-slate-900">{section.title}</h2>
          {section.items.map((item) => {
            const value = answers[String(item.id)] || "";
            const isChoice = item.question_type === "choice" && item.options.length > 0;
            return (
              <Card key={item.id} className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-slate-900">{item.order_no}.</span>
                  <span className={cx("rounded-full px-2 py-0.5 text-xs", ORIGIN_BADGE[item.origin] ?? "bg-slate-100")}>
                    {ORIGINS[item.origin] ?? item.origin}
                  </span>
                  <span className="ml-auto text-xs text-slate-400">{item.score} 分</span>
                </div>
                <Markdown text={item.stem} className="whitespace-pre-wrap" />
                {isChoice ? (
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {item.options.map((opt) => {
                      const letter = opt.trim().slice(0, 1).toUpperCase();
                      const selected = value === letter;
                      return (
                        <button
                          key={opt}
                          type="button"
                          onClick={() => setAnswer(item.id, letter)}
                          className={cx(
                            "flex items-start gap-2 rounded-xl border px-3 py-2 text-left text-sm transition",
                            selected
                              ? "border-blue-500 bg-blue-50 text-blue-800"
                              : "border-slate-200 bg-white text-slate-700 hover:border-slate-300",
                          )}
                        >
                          <span
                            className={cx(
                              "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border text-[10px]",
                              selected ? "border-blue-600 bg-blue-600 text-white" : "border-slate-300",
                            )}
                          >
                            {selected ? "✓" : ""}
                          </span>
                          <span>
                            <InlineMath text={opt} />
                          </span>
                        </button>
                      );
                    })}
                  </div>
                ) : (
                  <textarea
                    className={cx(inputClass, "min-h-20")}
                    placeholder="在这里写下你的答案或解答过程…"
                    value={value}
                    onChange={(e) => setAnswer(item.id, e.target.value)}
                  />
                )}
              </Card>
            );
          })}
        </section>
      ))}

      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-slate-500">
          已作答 {answeredCount}/{allItems.length} 题 · 已用时约 {elapsedMin} 分钟
        </div>
        <Button onClick={submit} disabled={submitting}>
          {submitting ? "批改中…" : "提交并批改"}
        </Button>
      </Card>
      <p className="text-xs text-slate-400">提交后自动批改：答错的题会记入错题本，并更新薄弱点分析。</p>
    </div>
  );
}
