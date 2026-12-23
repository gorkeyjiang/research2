import { useState } from "react";
import type { ExtractDraft, KPRow, Mistake } from "./types";
import { dateInputValue, FORMATS, REASONS, SUBJECTS } from "./constants";
import { Button, Field, ImageList, inputClass, Stars } from "./ui";
import { cx } from "./components";

export interface MistakeFormValues {
  question_text: string;
  optionsText: string;
  question_format: string;
  subject: string;
  domain: string;
  grade: string;
  source: string;
  occurred_on: string;
  error_reason: string;
  difficulty: number;
  student_answer: string;
  correct_answer: string;
  ai_summary: string;
  images: string[];
  kp_names: string[];
}

export function emptyForm(): MistakeFormValues {
  return {
    question_text: "",
    optionsText: "",
    question_format: "solve",
    subject: "math",
    domain: "",
    grade: "",
    source: "",
    occurred_on: dateInputValue(new Date()),
    error_reason: "concept",
    difficulty: 3,
    student_answer: "",
    correct_answer: "",
    ai_summary: "",
    images: [],
    kp_names: [],
  };
}

export function formFromMistake(m: Mistake): MistakeFormValues {
  return {
    question_text: m.question_text,
    optionsText: (m.options || []).join("\n"),
    question_format: m.question_format,
    subject: m.subject,
    domain: m.domain,
    grade: m.grade,
    source: m.source,
    occurred_on: m.occurred_on || dateInputValue(new Date()),
    error_reason: m.error_reason,
    difficulty: m.difficulty,
    student_answer: m.student_answer,
    correct_answer: m.correct_answer,
    ai_summary: m.ai_summary,
    images: m.images || [],
    kp_names: (m.knowledge_points || []).map((kp) => kp.name),
  };
}

export function formFromDraft(d: ExtractDraft): MistakeFormValues {
  return {
    ...emptyForm(),
    question_text: d.question_text,
    optionsText: (d.options || []).join("\n"),
    question_format: d.question_format,
    subject: d.subject,
    domain: d.domain,
    error_reason: d.error_reason,
    difficulty: d.difficulty,
    student_answer: d.student_answer,
    correct_answer: d.correct_answer,
    ai_summary: d.ai_summary,
    images: d.images || [],
    kp_names: (d.knowledge_points || []).map((kp) => kp.name),
  };
}

export function payloadFromForm(v: MistakeFormValues) {
  return {
    question_text: v.question_text.trim(),
    options: v.optionsText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean),
    question_format: v.question_format,
    subject: v.subject,
    domain: v.domain.trim(),
    grade: v.grade.trim(),
    source: v.source.trim(),
    occurred_on: v.occurred_on,
    error_reason: v.error_reason,
    difficulty: v.difficulty,
    student_answer: v.student_answer.trim(),
    correct_answer: v.correct_answer.trim(),
    ai_summary: v.ai_summary.trim(),
    images: v.images,
    kp_names: v.kp_names,
  };
}

export function MistakeForm({
  value,
  onChange,
  availableKps,
  showImages = true,
}: {
  value: MistakeFormValues;
  onChange: (patch: Partial<MistakeFormValues>) => void;
  availableKps: KPRow[];
  showImages?: boolean;
}) {
  const [kpInput, setKpInput] = useState("");
  const kpOptions = availableKps
    .filter((kp) => kp.subject === value.subject && !kp.is_group)
    .map((kp) => kp.name);

  const addKp = (name: string) => {
    const trimmed = name.trim();
    if (!trimmed || value.kp_names.includes(trimmed)) {
      setKpInput("");
      return;
    }
    onChange({ kp_names: [...value.kp_names, trimmed] });
    setKpInput("");
  };

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="学科">
          <select className={inputClass} value={value.subject} onChange={(e) => onChange({ subject: e.target.value })}>
            {Object.entries(SUBJECTS).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="题型">
          <select
            className={inputClass}
            value={value.question_format}
            onChange={(e) => onChange({ question_format: e.target.value })}
          >
            {Object.entries(FORMATS).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="错因">
          <select
            className={inputClass}
            value={value.error_reason}
            onChange={(e) => onChange({ error_reason: e.target.value })}
          >
            {Object.entries(REASONS).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="难度" hint={`${value.difficulty}/5`}>
          <div className="flex items-center gap-3 pt-1.5">
            <input
              type="range"
              min={1}
              max={5}
              step={1}
              value={value.difficulty}
              onChange={(e) => onChange({ difficulty: Number(e.target.value) })}
              className="w-full accent-blue-600"
            />
            <Stars value={value.difficulty} />
          </div>
        </Field>
      </div>

      <div>
        <span className="mb-1 block text-sm font-medium text-slate-700">
          知识点
          <span className="ml-2 text-xs font-normal text-slate-400">优先从已有知识点中选择，找不到再自建</span>
        </span>
        <div className="mb-2 flex flex-wrap gap-2">
          {value.kp_names.length === 0 && <span className="text-sm text-slate-400">还没有选择知识点</span>}
          {value.kp_names.map((name) => (
            <span
              key={name}
              className={cx(
                "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs",
                kpOptions.includes(name)
                  ? "border-blue-200 bg-blue-50 text-blue-700"
                  : "border-amber-200 bg-amber-50 text-amber-800",
              )}
            >
              {name}
              {!kpOptions.includes(name) && <span className="text-[10px]">（新）</span>}
              <button
                type="button"
                aria-label={`移除知识点 ${name}`}
                className="ml-0.5 text-slate-500 hover:text-slate-800"
                onClick={() => onChange({ kp_names: value.kp_names.filter((n) => n !== name) })}
              >
                ×
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            className={inputClass}
            list="kp-suggestions"
            placeholder="输入或选择知识点，例如：分数运算"
            value={kpInput}
            onChange={(e) => setKpInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addKp(kpInput);
              }
            }}
          />
          <datalist id="kp-suggestions">
            {kpOptions.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
          <Button variant="secondary" onClick={() => addKp(kpInput)}>
            添加
          </Button>
        </div>
      </div>

      <Field label="题目内容" hint="支持 $LaTeX$ 公式">
        <textarea
          className={cx(inputClass, "min-h-28 leading-relaxed")}
          value={value.question_text}
          onChange={(e) => onChange({ question_text: e.target.value })}
          placeholder="输入完整题目（不含学生答案）"
        />
      </Field>

      <Field label="选项" hint="每行一个，仅选择题需要">
        <textarea
          className={cx(inputClass, "min-h-20")}
          value={value.optionsText}
          onChange={(e) => onChange({ optionsText: e.target.value })}
          placeholder={"A. ...\nB. ...\nC. ...\nD. ..."}
        />
      </Field>

      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="我的答案">
          <textarea
            className={cx(inputClass, "min-h-20")}
            value={value.student_answer}
            onChange={(e) => onChange({ student_answer: e.target.value })}
            placeholder="孩子写的答案"
          />
        </Field>
        <Field label="正确答案">
          <textarea
            className={cx(inputClass, "min-h-20")}
            value={value.correct_answer}
            onChange={(e) => onChange({ correct_answer: e.target.value })}
            placeholder="标准答案"
          />
        </Field>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="来源" hint="选填">
          <input
            className={inputClass}
            value={value.source}
            onChange={(e) => onChange({ source: e.target.value })}
            placeholder="例如：单元测验 / 作业"
          />
        </Field>
        <Field label="日期">
          <input
            type="date"
            className={inputClass}
            value={value.occurred_on}
            onChange={(e) => onChange({ occurred_on: e.target.value })}
          />
        </Field>
        <Field label="年级" hint="选填">
          <input
            className={inputClass}
            value={value.grade}
            onChange={(e) => onChange({ grade: e.target.value })}
            placeholder="例如：五年级"
          />
        </Field>
      </div>

      <Field label="AI 小结 / 备注" hint="选填">
        <textarea
          className={cx(inputClass, "min-h-16")}
          value={value.ai_summary}
          onChange={(e) => onChange({ ai_summary: e.target.value })}
        />
      </Field>

      {showImages && value.images.length > 0 && (
        <div>
          <span className="mb-1 block text-sm font-medium text-slate-700">原题图片</span>
          <ImageList
            images={value.images}
            onRemove={(index) => onChange({ images: value.images.filter((_, i) => i !== index) })}
          />
        </div>
      )}
    </div>
  );
}
