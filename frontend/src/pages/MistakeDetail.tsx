import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { apiDelete, apiGet, apiPatch, apiPost, errorMessage } from "../api";
import { Card, ErrorBox, Loading, PageTitle } from "../components";
import { DetailView } from "../DetailView";
import { ExplainPanel } from "../ExplainPanel";
import { formFromMistake, MistakeForm, payloadFromForm, type MistakeFormValues } from "../MistakeForm";
import { TutorPanel } from "../TutorPanel";
import type { KPRow, Mistake } from "../types";
import { Button } from "../ui";

export default function MistakeDetail() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const justCreated = searchParams.get("new") === "1";

  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<MistakeFormValues | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const {
    data: mistake,
    isLoading,
    error: loadError,
  } = useQuery({
    queryKey: ["mistake", id],
    queryFn: () => apiGet<Mistake>(`/api/mistakes/${id}`),
    enabled: Boolean(id),
  });
  const kpQuery = useQuery({ queryKey: ["kps"], queryFn: () => apiGet<KPRow[]>("/api/knowledge-points") });

  const refreshAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["mistake", id] });
    await queryClient.invalidateQueries({ queryKey: ["mistakes"] });
    await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    await queryClient.invalidateQueries({ queryKey: ["weakness"] });
  };

  const startEdit = () => {
    if (!mistake) return;
    setForm(formFromMistake(mistake));
    setEditing(true);
    setError("");
  };

  const cancelEdit = () => {
    setEditing(false);
    setForm(null);
    setError("");
  };

  const saveEdit = async () => {
    if (!form) return;
    setBusy(true);
    setError("");
    try {
      const updated = await apiPatch<Mistake>(`/api/mistakes/${id}`, payloadFromForm(form));
      queryClient.setQueryData(["mistake", id], (old: Mistake | undefined) =>
        old ? { ...old, ...updated, tutor_messages: old.tutor_messages } : updated,
      );
      setEditing(false);
      setForm(null);
      await refreshAll();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleAttempt = async (result: "correct" | "partial" | "wrong") => {
    setError("");
    setBusy(true);
    try {
      const updated = await apiPost<Mistake>(`/api/mistakes/${id}/attempts`, { result, source: "redo" });
      queryClient.setQueryData(["mistake", id], (old: Mistake | undefined) =>
        old ? { ...updated, tutor_messages: old.tutor_messages, explanation: old.explanation } : updated,
      );
      await refreshAll();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm("确定删除这道错题吗？删除后无法恢复。")) return;
    try {
      await apiDelete(`/api/mistakes/${id}`);
      await queryClient.invalidateQueries({ queryKey: ["mistakes"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate("/mistakes", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  if (isLoading) return <Loading />;
  if (loadError || !mistake) return <ErrorBox error={loadError || "错题不存在"} />;

  if (editing && form) {
    return (
      <div className="space-y-4">
        <PageTitle title="编辑错题" subtitle="修改后保存即可更新" />
        <Card>
          <MistakeForm
            value={form}
            onChange={(patch) => setForm((prev) => (prev ? { ...prev, ...patch } : prev))}
            availableKps={kpQuery.data || []}
          />
        </Card>
        {error && <ErrorBox error={error} />}
        <div className="flex flex-wrap gap-2">
          <Button onClick={saveEdit} disabled={busy}>
            {busy ? "保存中…" : "保存修改"}
          </Button>
          <Button variant="secondary" onClick={cancelEdit} disabled={busy}>
            取消
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageTitle
        title="错题详情"
        subtitle={justCreated ? "已保存到错题本，可以生成讲解或标记重做结果" : undefined}
        right={
          <>
            <Button variant="secondary" onClick={startEdit}>
              编辑
            </Button>
            <Button variant="danger" onClick={handleDelete}>
              删除
            </Button>
          </>
        }
      />
      {error && <ErrorBox error={error} />}

      <DetailView mistake={mistake} busy={busy} onAttempt={handleAttempt} />

      <ExplainPanel mistake={mistake} />
      <TutorPanel mistake={mistake} />
    </div>
  );
}
