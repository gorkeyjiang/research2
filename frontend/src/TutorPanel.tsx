import { useEffect, useRef, useState } from "react";
import { errorMessage, streamSSE } from "./api";
import { Card, cx, ErrorBox, Markdown } from "./components";
import type { Mistake, TutorMessage } from "./types";
import { Button, inputClass } from "./ui";

const QUICK_QUESTIONS = ["我还是不太懂，能再讲一遍吗？", "第一步为什么这样做？", "出个类似的题考考我"];

export function TutorPanel({ mistake }: { mistake: Mistake }) {
  const [messages, setMessages] = useState<TutorMessage[]>(mistake.tutor_messages || []);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setMessages(mistake.tutor_messages || []);
  }, [mistake.id]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "nearest" });
  }, [messages]);

  const send = async (preset?: string) => {
    const question = (preset ?? input).trim();
    if (!question || streaming) return;
    setError("");
    if (!preset) setInput("");
    const stamp = new Date().toISOString();
    setMessages((prev) => [
      ...prev,
      { id: -Date.now(), role: "user", content: question, created_at: stamp },
      { id: -Date.now() - 1, role: "assistant", content: "", created_at: stamp },
    ]);
    setStreaming(true);
    try {
      await streamSSE(`/api/mistakes/${mistake.id}/tutor`, { question, session_id: "default" }, (delta) => {
        setMessages((prev) => {
          const next = [...prev];
          const last = next[next.length - 1];
          if (last && last.role === "assistant") {
            next[next.length - 1] = { ...last, content: last.content + delta };
          }
          return next;
        });
      });
    } catch (err) {
      setError(errorMessage(err));
      setMessages((prev) => (prev[prev.length - 1]?.content === "" ? prev.slice(0, -1) : prev));
    } finally {
      setStreaming(false);
    }
  };

  return (
    <Card className="space-y-3">
      <h2 className="font-semibold text-slate-900">追问 AI 老师</h2>
      <div className="max-h-96 space-y-2.5 overflow-y-auto rounded-xl bg-slate-50 p-3">
        {messages.length === 0 && (
          <p className="text-sm text-slate-500">哪里没弄懂？直接问，比如“为什么先通分？”</p>
        )}
        {messages.map((msg) => (
          <div key={msg.id} className={cx("flex", msg.role === "user" ? "justify-end" : "justify-start")}>
            <div
              className={cx(
                "max-w-[88%] rounded-2xl px-3.5 py-2 text-sm shadow-sm",
                msg.role === "user"
                  ? "rounded-br-md bg-blue-600 text-white"
                  : "rounded-bl-md border border-slate-200 bg-white text-slate-800",
              )}
            >
              {msg.role === "assistant" ? (
                <Markdown text={msg.content || "…"} />
              ) : (
                <span className="whitespace-pre-wrap">{msg.content}</span>
              )}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      <div className="flex flex-wrap gap-1.5">
        {QUICK_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={streaming}
            onClick={() => send(q)}
            className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600 hover:border-blue-300 hover:text-blue-600 disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      {error && <ErrorBox error={error} />}

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <input
          className={inputClass}
          placeholder="输入你的问题…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={streaming}
        />
        <Button type="submit" disabled={streaming || !input.trim()}>
          {streaming ? "思考中…" : "发送"}
        </Button>
      </form>
    </Card>
  );
}
