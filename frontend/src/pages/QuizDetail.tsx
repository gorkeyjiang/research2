import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiDelete, apiGet, apiPost, errorMessage } from "../api";
import { Card, ErrorBox, Loading, PageTitle, StatusBadge } from "../components";
import { formatDateTime, PAPER_STATUS } from "../constants";
import { QuizItemCard } from "../QuizItemCard";
import type { QuizPaper } from "../types";
import { Button } from "../ui";

const GENERATING = ["queued", "blueprint", "generating"];

export default function QuizDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [actionError, setActionError] = useState("");

  const {
    data: paper,
    isLoading,
    error,
  } = useQuery({
    queryKey: ["quiz", id],
    queryFn: () => apiGet<QuizPaper>(`/api/quizzes/${id}`),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && GENERATING.includes(status) ? 1500 : false;
    },
  });

  const retry = async () => {
    setActionError("");
    try {
      await apiPost(`/api/quizzes/${id}/retry`);
      await queryClient.invalidateQueries({ queryKey: ["quiz", id] });
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  const remove = async () => {
    if (!window.confirm("确定删除这份周卷吗？删除后可重新生成。")) return;
    try {
      await apiDelete(`/api/quizzes/${id}`);
      await queryClient.invalidateQueries({ queryKey: ["quizzes"] });
      navigate("/quizzes", { replace: true });
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  if (isLoading) return <Loading />;
  if (error || !paper) return <ErrorBox error={error || "试卷不存在"} />;

  if (GENERATING.includes(paper.status)) {
    const total = paper.progress?.total ?? paper.item_count ?? 0;
    const done = paper.progress?.done ?? 0;
    const percent = total > 0 ? Math.round((done / total) * 100) : 10;
    return (
      <div className="space-y-4">
        <PageTitle title={paper.title} subtitle="周卷生成中" />
        <Card className="space-y-4 py-8 text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-blue-100 border-t-blue-600" />
          <div className="text-base font-medium text-slate-800">
            {PAPER_STATUS[paper.status] ?? paper.status}
            {total > 0 ? `（${done}/${total} 题）` : "…"}
          </div>
          <div className="mx-auto h-2 max-w-sm overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-blue-500 transition-all" style={{ width: `${percent}%` }} />
          </div>
          <p className="text-sm text-slate-500">正在根据薄弱点组卷，可以离开此页面，生成会在后台继续。</p>
          <div>
            <Link to="/quizzes">
              <Button variant="secondary">返回周卷列表</Button>
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  if (paper.status === "error") {
    return (
      <div className="space-y-4">
        <PageTitle title={paper.title} subtitle="生成失败" />
        <ErrorBox error={paper.error_message || "周卷生成失败"} />
        {actionError && <ErrorBox error={actionError} />}
        <div className="flex flex-wrap gap-2">
          <Button onClick={retry}>重新生成</Button>
          <Button variant="secondary" onClick={remove}>
            删除
          </Button>
          <Link to="/quizzes">
            <Button variant="ghost">返回列表</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageTitle
        title={paper.title}
        subtitle={`${paper.week_start} ~ ${paper.week_end} · 建议 ${paper.duration_min} 分钟 · 满分 ${paper.total_score} 分`}
        right={<StatusBadge status={paper.status} label={PAPER_STATUS[paper.status] ?? paper.status} />}
      />
      {actionError && <ErrorBox error={actionError} />}

      {paper.attempt && (
        <Card className="space-y-1 border-blue-200 bg-blue-50">
          <div className="text-sm font-medium text-blue-900">
            已批改 · 得分 {paper.attempt.total_score} / {paper.total_score}（{formatDateTime(paper.attempt.submitted_at)}）
          </div>
          {paper.attempt.ai_feedback && <div className="text-sm text-blue-800">{paper.attempt.ai_feedback}</div>}
        </Card>
      )}

      <Card className="flex flex-wrap gap-2">
        <Link to={`/quizzes/${paper.id}/take`}>
          <Button>{paper.attempt ? "重新作答" : "开始作答"}</Button>
        </Link>
        <a href={`/api/quizzes/${paper.id}/print?part=paper`} target="_blank" rel="noreferrer">
          <Button variant="secondary">🖨️ 打印试卷（A4）</Button>
        </a>
        <a href={`/api/quizzes/${paper.id}/print?part=answer`} target="_blank" rel="noreferrer">
          <Button variant="secondary">📄 打印答案与解析</Button>
        </a>
        <Button variant="danger" onClick={remove}>
          删除
        </Button>
      </Card>

      {paper.error_message && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          {paper.error_message}
        </div>
      )}

      {paper.sections.map((section) => (
        <section key={section.id} className="space-y-2.5">
          <h2 className="flex items-center gap-2 pt-2 text-base font-bold text-slate-900">
            {section.title}
            <span className="text-xs font-normal text-slate-400">{section.score} 分</span>
          </h2>
          {section.items.map((item) => (
            <QuizItemCard key={item.id} item={item} paperId={paper.id} />
          ))}
        </section>
      ))}
    </div>
  );
}
