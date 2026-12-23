import { Fragment, type ReactNode } from "react";
import katex from "katex";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { STATUS_BADGE, STATUSES, SUBJECTS, SUBJECT_BADGE } from "./constants";
import { normalizeMath, splitMath } from "./math";
import { cx } from "./utils";

export { cx } from "./utils";
export { Empty, ErrorBox, Loading } from "./ui";

export function Markdown({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cx("md-body", className)}>
      <ReactMarkdown remarkPlugins={[remarkMath, remarkGfm]} rehypePlugins={[rehypeKatex as never]}>
        {normalizeMath(text || "")}
      </ReactMarkdown>
    </div>
  );
}

function renderMath(tex: string, display: boolean): string {
  try {
    return katex.renderToString(tex, { throwOnError: false, displayMode: display, strict: "ignore" });
  } catch {
    return "";
  }
}

/**
 * 行内公式：把文本里的 $...$ / \(...\) / $$...$$ 用 KaTeX 渲染成行内元素，其余当普通文字。
 * 只产生 <span>，可以安全放在 line-clamp 截断的预览卡片里（Markdown 会产生 <p> 破坏截断）。
 */
export function InlineMath({ text, className }: { text: string; className?: string }) {
  const segments = splitMath(text || "");
  return (
    <span className={className}>
      {segments.map((seg, index) =>
        seg.kind === "text" ? (
          <Fragment key={index}>{seg.value}</Fragment>
        ) : (
          // KaTeX 输出的是受控 HTML，无用户注入风险；预览里块级公式也按行内排版
          <span key={index} dangerouslySetInnerHTML={{ __html: renderMath(seg.value, false) }} />
        ),
      )}
    </span>
  );
}

export function SubjectBadge({ subject }: { subject: string }) {
  return (
    <span
      className={cx(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
        SUBJECT_BADGE[subject] ?? "border-slate-200 bg-slate-100 text-slate-600",
      )}
    >
      {SUBJECTS[subject] ?? subject}
    </span>
  );
}

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  return (
    <span
      className={cx(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium",
        STATUS_BADGE[status] ?? "border-slate-200 bg-slate-100 text-slate-600",
      )}
    >
      {label ?? STATUSES[status] ?? status}
    </span>
  );
}

export function SubjectTabs({
  value,
  onChange,
  counts,
  allowAll = true,
}: {
  value: string;
  onChange: (value: string) => void;
  counts?: Record<string, number>;
  allowAll?: boolean;
}) {
  const items = [
    ...(allowAll ? [{ key: "", label: "全部" }] : []),
    ...Object.entries(SUBJECTS).map(([key, label]) => ({ key, label })),
  ];
  return (
    <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1 py-1">
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          onClick={() => onChange(item.key)}
          className={cx(
            "shrink-0 rounded-full border px-3.5 py-1.5 text-sm transition",
            value === item.key
              ? "border-blue-600 bg-blue-600 font-medium text-white shadow-sm"
              : "border-slate-200 bg-white text-slate-600 hover:border-slate-300",
          )}
        >
          {item.label}
          {counts && counts[item.key] !== undefined && (
            <span className="ml-1 text-xs opacity-80">{counts[item.key]}</span>
          )}
        </button>
      ))}
    </div>
  );
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cx("rounded-2xl border border-slate-200 bg-white p-4 shadow-sm", className)}>
      {children}
    </div>
  );
}

export function PageTitle({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <div className="mb-4 flex items-start justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold text-slate-900">{title}</h1>
        {subtitle && <div className="mt-1 text-sm text-slate-500">{subtitle}</div>}
      </div>
      {right && <div className="flex shrink-0 items-center gap-2">{right}</div>}
    </div>
  );
}

export function Tag({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center rounded-lg bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
      {children}
    </span>
  );
}

export function DemoBanner() {
  return (
    <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
      当前为<strong>演示模式</strong>（未配置模型 API Key）：识别、讲解、出题均为占位内容。请到「设置」查看配置方法后重启服务。
    </div>
  );
}
