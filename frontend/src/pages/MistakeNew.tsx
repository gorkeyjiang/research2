import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { apiGet, apiPost, apiUpload, errorMessage } from "../api";
import { Card, DemoBanner, cx, ErrorBox, PageTitle } from "../components";
import { SUBJECTS } from "../constants";
import { emptyForm, formFromDraft, MistakeForm, payloadFromForm, type MistakeFormValues } from "../MistakeForm";
import type { ExtractDraft, KPRow, Meta, Mistake } from "../types";
import { Button, Field, inputClass } from "../ui";

export default function MistakeNew() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const cameraRef = useRef<HTMLInputElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);

  const [files, setFiles] = useState<File[]>([]);
  const [previews, setPreviews] = useState<string[]>([]);
  const [text, setText] = useState("");
  const [hintSubject, setHintSubject] = useState("");
  const [recognizing, setRecognizing] = useState(false);
  const [extractError, setExtractError] = useState("");
  const [mode, setMode] = useState("");
  const [step, setStep] = useState<"input" | "confirm">("input");
  const [form, setForm] = useState<MistakeFormValues>(emptyForm());
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");

  const metaQuery = useQuery({ queryKey: ["meta"], queryFn: () => apiGet<Meta>("/api/meta") });
  const kpQuery = useQuery({ queryKey: ["kps"], queryFn: () => apiGet<KPRow[]>("/api/knowledge-points") });

  const onPickFiles = (list: FileList | null) => {
    if (!list || list.length === 0) return;
    const picked = Array.from(list);
    setFiles((prev) => [...prev, ...picked]);
    setPreviews((prev) => [...prev, ...picked.map((file) => URL.createObjectURL(file))]);
  };

  const removePicked = (index: number) => {
    URL.revokeObjectURL(previews[index]);
    setFiles((prev) => prev.filter((_, i) => i !== index));
    setPreviews((prev) => prev.filter((_, i) => i !== index));
  };

  const patchForm = (patch: Partial<MistakeFormValues>) => setForm((prev) => ({ ...prev, ...patch }));

  const handleRecognize = async () => {
    setExtractError("");
    if (files.length === 0 && !text.trim()) {
      setExtractError("请先拍照 / 选择图片，或输入题目文字");
      return;
    }
    setRecognizing(true);
    try {
      const fd = new FormData();
      files.forEach((file) => fd.append("files", file, file.name || "image.jpg"));
      fd.append("text", text);
      if (hintSubject) fd.append("subject", hintSubject);
      const draft = await apiUpload<ExtractDraft>("/api/mistakes/extract", fd);
      setMode(draft.mode);
      const next = formFromDraft(draft);
      next.grade = next.grade || metaQuery.data?.student.grade || "";
      setForm(next);
      setStep("confirm");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setExtractError(errorMessage(err));
    } finally {
      setRecognizing(false);
    }
  };

  const handleManual = () => {
    setMode("manual");
    setForm({
      ...emptyForm(),
      question_text: text,
      subject: hintSubject || "math",
      grade: metaQuery.data?.student.grade || "",
    });
    setStep("confirm");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleSave = async () => {
    setSaveError("");
    if (!form.question_text.trim() && form.images.length === 0) {
      setSaveError("题目内容和图片不能都为空");
      return;
    }
    setSaving(true);
    try {
      const created = await apiPost<Mistake>("/api/mistakes", payloadFromForm(form));
      await queryClient.invalidateQueries({ queryKey: ["mistakes"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      await queryClient.invalidateQueries({ queryKey: ["kps"] });
      navigate(`/mistakes/${created.id}?new=1`, { replace: true });
    } catch (err) {
      setSaveError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const inputA = inputClass;

  return (
    <div className="space-y-4">
      <PageTitle
        title="录入错题"
        subtitle={step === "input" ? "拍照或输入题目，AI 帮你自动分类和标注知识点" : "核对识别结果，确认后保存"}
      />
      {metaQuery.data?.llm.provider === "fake" && <DemoBanner />}

      {step === "input" && (
        <Card className="space-y-4">
          <div>
            <span className="mb-1 block text-sm font-medium text-slate-700">拍照 / 上传题目图片</span>
            <input
              ref={cameraRef}
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                onPickFiles(e.target.files);
                e.target.value = "";
              }}
            />
            <input
              ref={galleryRef}
              type="file"
              accept="image/*"
              multiple
              className="hidden"
              onChange={(e) => {
                onPickFiles(e.target.files);
                e.target.value = "";
              }}
            />
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => cameraRef.current?.click()}>📷 拍照</Button>
              <Button variant="secondary" onClick={() => galleryRef.current?.click()}>
                🖼️ 从相册选择
              </Button>
            </div>
            <p className="mt-2 text-xs text-slate-400">支持 JPG / PNG / HEIC（iPhone 原图），上传后自动压缩。</p>
            {previews.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {previews.map((src, index) => (
                  <div key={src} className="relative">
                    <img
                      src={src}
                      alt="待识别图片"
                      className="h-24 w-24 rounded-xl border border-slate-200 object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => removePicked(index)}
                      className="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-slate-800 text-xs text-white"
                      aria-label="移除图片"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <Field label="题目文字" hint="选填；图片识别不理想时可直接粘贴/输入题目">
            <textarea
              className={cx(inputA, "min-h-24")}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="例如：计算 1/2 + 1/3 = ？"
            />
          </Field>

          <Field label="学科提示" hint="选填；不确定就选“自动识别”">
            <select className={inputA} value={hintSubject} onChange={(e) => setHintSubject(e.target.value)}>
              <option value="">自动识别</option>
              {Object.entries(SUBJECTS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </Field>

          {extractError && <ErrorBox error={extractError} />}
          <div className="flex flex-wrap gap-2">
            <Button onClick={handleRecognize} disabled={recognizing}>
              {recognizing ? "AI 识别中…" : "✨ AI 识别并整理"}
            </Button>
            {files.length === 0 && (
              <Button variant="secondary" onClick={handleManual}>
                跳过识别，手动填写
              </Button>
            )}
          </div>
        </Card>
      )}

      {step === "confirm" && (
        <>
          {mode === "fake" && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              当前是演示模式，识别结果为占位内容，请手动填写或修改题目信息。
            </div>
          )}
          <Card>
            <MistakeForm value={form} onChange={patchForm} availableKps={kpQuery.data || []} />
          </Card>
          {saveError && <ErrorBox error={saveError} />}
          <div className="flex flex-wrap gap-2">
            <Button onClick={handleSave} disabled={saving}>
              {saving ? "保存中…" : "保存错题"}
            </Button>
            <Button variant="secondary" onClick={() => setStep("input")}>
              返回重新识别
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
