export const SUBJECT_KEYS = ["chinese", "math", "english", "science"] as const;

export const SUBJECTS: Record<string, string> = {
  chinese: "语文",
  math: "数学",
  english: "英语",
  science: "自然科学",
};

export const SUBJECT_BADGE: Record<string, string> = {
  chinese: "bg-rose-100 text-rose-700 border-rose-200",
  math: "bg-blue-100 text-blue-700 border-blue-200",
  english: "bg-violet-100 text-violet-700 border-violet-200",
  science: "bg-emerald-100 text-emerald-700 border-emerald-200",
};

export const SUBJECT_BAR: Record<string, string> = {
  chinese: "bg-rose-500",
  math: "bg-blue-500",
  english: "bg-violet-500",
  science: "bg-emerald-500",
};

export const REASONS: Record<string, string> = {
  concept: "概念不清",
  reading: "审题失误",
  calculation: "计算错误",
  method: "方法不当",
  memory: "记忆不牢",
  expression: "表达不规范",
  careless: "粗心大意",
};

export const FORMATS: Record<string, string> = {
  choice: "选择题",
  fill: "填空题",
  solve: "解答题",
  reading: "阅读理解",
  writing: "作文/写作",
  other: "其他",
};

export const STATUSES: Record<string, string> = {
  open: "待复习",
  learning: "学习中",
  mastered: "已掌握",
  archived: "已归档",
};

export const STATUS_BADGE: Record<string, string> = {
  open: "bg-amber-100 text-amber-800 border-amber-200",
  learning: "bg-sky-100 text-sky-800 border-sky-200",
  mastered: "bg-emerald-100 text-emerald-800 border-emerald-200",
  archived: "bg-slate-100 text-slate-600 border-slate-200",
  queued: "bg-slate-100 text-slate-600 border-slate-200",
  blueprint: "bg-sky-100 text-sky-700 border-sky-200",
  generating: "bg-sky-100 text-sky-700 border-sky-200",
  ready: "bg-emerald-100 text-emerald-700 border-emerald-200",
  graded: "bg-blue-100 text-blue-700 border-blue-200",
  error: "bg-red-100 text-red-700 border-red-200",
};

export const PAPER_STATUS: Record<string, string> = {
  queued: "排队中",
  blueprint: "分析薄弱点",
  generating: "生成题目中",
  ready: "待作答",
  graded: "已批改",
  error: "生成失败",
  draft: "草稿",
};

export const ORIGINS: Record<string, string> = {
  redo: "错题重做",
  variant: "错题变式",
  new: "新题",
};

export const ORIGIN_BADGE: Record<string, string> = {
  redo: "bg-amber-100 text-amber-800",
  variant: "bg-indigo-100 text-indigo-700",
  new: "bg-teal-100 text-teal-700",
};

export const EXPLAIN_MODES: Record<string, string> = {
  standard: "标准讲解",
  socratic: "引导式讲解",
  simple: "更简单的讲法",
};

export const MIX_PRESETS: { label: string; hint: string; mix: { redo: number; variant: number; new: number } }[] = [
  { label: "均衡", hint: "3 成重做 · 4 成变式 · 3 成新题", mix: { redo: 0.3, variant: 0.4, new: 0.3 } },
  { label: "多练错题", hint: "5 成重做 · 3 成变式 · 2 成新题", mix: { redo: 0.5, variant: 0.3, new: 0.2 } },
  { label: "多练新题", hint: "1 成重做 · 4 成变式 · 5 成新题", mix: { redo: 0.1, variant: 0.4, new: 0.5 } },
];

export function dateInputValue(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "";
  return value.replace("T", " ").slice(0, 16);
}

export function formatDate(value?: string | null): string {
  if (!value) return "";
  return value.slice(0, 10);
}

export function uploadUrl(path: string): string {
  return path.startsWith("/") ? path : `/${path}`;
}
