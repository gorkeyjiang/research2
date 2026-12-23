import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { errorMessage, streamSSE } from "./api";
import { Card, cx, ErrorBox, Markdown } from "./components";
import { EXPLAIN_MODES } from "./constants";
import type { Mistake } from "./types";
import { Button } from "./ui";

export function ExplainPanel({ mistake }: { mistake: Mistake }) {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState(mistake.explanation_mode || "standard");
  const [content, setContent] = useState(mistake.explanation || "");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setContent(mistake.explanation || "");
    setMode(mistake.explanation_mode || "standard");
  }, [mistake.id]);

  const generate = async (modeToUse: string, force: boolean) => {
    setError("");
    setStreaming(true);
    if (force) setContent("");
    try {
      await streamSSE(`/api/mistakes/${mistake.id}/explain`, { mode: modeToUse, force }, (delta) => {
        setContent((prev) => prev + delta);
      });
      await queryClient.invalidateQueries({ queryKey: ["mistake", mistake.id] });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setStreaming(false);
    }
  };

  const switchMode = (next: string) => {
    if (streaming) return;
    setMode(next);
    setContent(next === mistake.explanation_mode ? mistake.explanation || "" : "");
  };

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold text-slate-900">AI 讲解</h2>
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(EXPLAIN_MODES).map(([key, label]) => (
            <button
              key={key}
              type="button"
              disabled={streaming}
              onClick={() => switchMode(key)}
              className={cx(
                "rounded-full border px-2.5 py-1 text-xs transition disabled:opacity-50",
                mode === key
                  ? "border-blue-600 bg-blue-600 text-white"
                  : "border-slate-200 bg-white text-slate-600 hover:border-slate-300",
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {content ? (
        <Markdown text={content} />
      ) : (
        <p className="text-sm text-slate-500">
          还没有讲解。点击下面按钮，AI 老师会讲清思路、错因，并给出一道变式练习。
        </p>
      )}
      {error && <ErrorBox error={error} />}

      <div className="flex flex-wrap gap-2">
        <Button onClick={() => generate(mode, !content)} disabled={streaming}>
          {streaming ? "讲解生成中…" : content ? "重新讲解" : "生成讲解"}
        </Button>
        {content && !streaming && (
          <Button variant="secondary" onClick={() => generate(mode, true)}>
            重新生成（换一种说法）
          </Button>
        )}
      </div>
    </Card>
  );
}
