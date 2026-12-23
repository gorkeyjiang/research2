import type { ButtonHTMLAttributes, ReactNode } from "react";
import { errorMessage } from "./api";
import { uploadUrl } from "./constants";
import { cx } from "./utils";

export const inputClass =
  "w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
};

export function Button({ variant = "primary", className, ...rest }: ButtonProps) {
  const styles: Record<string, string> = {
    primary: "bg-blue-600 text-white shadow-sm hover:bg-blue-700 disabled:bg-blue-300",
    secondary: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 disabled:text-slate-300",
    danger: "border border-red-200 bg-red-50 text-red-700 hover:bg-red-100 disabled:opacity-50",
    ghost: "text-blue-600 hover:bg-blue-50 disabled:text-slate-300",
  };
  return (
    <button
      type="button"
      {...rest}
      className={cx(
        "inline-flex items-center justify-center gap-1 rounded-xl px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed",
        styles[variant],
        className,
      )}
    />
  );
}

export function Loading({ label = "加载中…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
      <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-blue-600" />
      {label}
    </div>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
      {errorMessage(error)}
    </div>
  );
}

export function Empty({
  title,
  hint,
  action,
}: {
  title: string;
  hint?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-dashed border-slate-300 bg-white/60 px-4 py-10 text-center">
      <div className="text-base font-medium text-slate-700">{title}</div>
      {hint && <div className="max-w-sm text-sm text-slate-500">{hint}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function Field({
  label,
  hint,
  children,
  className,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cx("block", className)}>
      <span className="mb-1 flex items-baseline gap-2 text-sm font-medium text-slate-700">
        {label}
        {hint && <span className="text-xs font-normal text-slate-400">{hint}</span>}
      </span>
      {children}
    </label>
  );
}

export function Stars({ value }: { value: number }) {
  const v = Math.max(0, Math.min(5, value || 0));
  return (
    <span className="text-sm tracking-tight text-amber-500" title={`难度 ${v}/5`}>
      {"★".repeat(v)}
      <span className="text-slate-300">{"★".repeat(5 - v)}</span>
    </span>
  );
}

export function ImageList({
  images,
  onRemove,
}: {
  images: string[];
  onRemove?: (index: number) => void;
}) {
  if (!images.length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {images.map((img, index) => (
        <div key={`${img}-${index}`} className="relative">
          <a href={uploadUrl(img)} target="_blank" rel="noreferrer">
            <img
              src={uploadUrl(img)}
              alt="错题图片"
              className="h-24 w-24 rounded-xl border border-slate-200 object-cover"
            />
          </a>
          {onRemove && (
            <button
              type="button"
              onClick={() => onRemove(index)}
              className="absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-slate-800 text-xs text-white"
              aria-label="移除图片"
            >
              ×
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
