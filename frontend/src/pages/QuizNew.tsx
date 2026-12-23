import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import { apiGet, apiPost, errorMessage } from "../api";
import { Card, cx, ErrorBox, PageTitle } from "../components";
import { dateInputValue, MIX_PRESETS, SUBJECTS, SUBJECT_KEYS } from "../constants";
import type { WeaknessData } from "../types";
import { Button, Field, inputClass } from "../ui";

interface GenerateResp {
  id: number;
  status: string;
}

export default function QuizNew() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const focusSubject = searchParams.get("subject") || "";

  const today = new Date();
  const weekAgo = new Date(today.getTime() - 6 * 86400000);

  const [title, setTitle] = useState("");
  const [weekStart, setWeekStart] = useState(dateInputValue(weekAgo));
  const [weekEnd, setWeekEnd] = useState(dateInputValue(today));
  const [counts, setCounts] = useState<Record<string, number>>(() => ({
    chinese: focusSubject && focusSubject !== "chinese" ? 0 : 2,
    math: focusSubject && focusSubject !== "math" ? 0 : 4,
    english: focusSubject && focusSubject !== "english" ? 0 : 2,
    science: focusSubject && focusSubject !== "science" ? 0 : 2,
  }));
  const [presetIndex, setPresetIndex] = useState(0);
  const [difficulty, setDifficulty] = useState("auto");
  const [duration, setDuration] = useState(40);
  const [scorePerItem, setScorePerItem] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const weaknessQuery = useQuery({
    queryKey: ["weakness", 30],
    queryFn: () => apiGet<WeaknessData>("/api/weakness?days=30"),
  });

  const total = SUBJECT_KEYS.reduce((sum, key) => sum + (counts[key] || 0), 0);

  const changeCount = (key: string, delta: number) =>
    setCounts((prev) => ({ ...prev, [key]: Math.max(0, Math.min(10, (prev[key] || 0) + delta)) }));

  const topNames = (subject: string): string[] => {
    const item = weaknessQuery.data?.subjects.find((s) => s.subject === subject);
    return (item?.weak_points || []).slice(0, 2).map((w) => w.name);
  };

  const generate = async () => {
    setError("");
    if (total <= 0) {
      setError("请至少为一个学科安排题目数量");
      return;
    }
    setBusy(true);
    try {
      const resp = await apiPost<GenerateResp>("/api/quizzes/generate", {
        title: title.trim(),
        week_start: weekStart,
        week_end: weekEnd,
        subjects: counts,
        mix: MIX_PRESETS[presetIndex].mix,
        difficulty,
        duration_min: Number(duration) || 40,
        score_per_item: Number(scorePerItem) || 5,
      });
      navigate(`/quizzes/${resp.id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <PageTitle title="新建周卷" subtitle="优先围绕薄弱知识点出题：错题重做 + 变式题 + 新题" />

      <Card className="space-y-4">
        <Field label="周卷标题" hint="选填，留空自动按周次命名">
          <input
            className={inputClass}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="例如：第 8 周错题周卷"
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="统计起始日期">
            <input type="date" className={inputClass} value={weekStart} onChange={(e) => setWeekStart(e.target.value)} />
          </Field>
          <Field label="统计结束日期">
            <input type="date" className={inputClass} value={weekEnd} onChange={(e) => setWeekEnd(e.target.value)} />
          </Field>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="font-semibold text-slate-900">各学科题量</h2>
        <div className="space-y-2.5">
          {SUBJECT_KEYS.map((key) => (
            <div key={key} className="flex items-center gap-3 rounded-xl border border-slate-200 px-3 py-2">
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium text-slate-800">{SUBJECTS[key]}</div>
                <div className="truncate text-xs text-slate-400">
                  {topNames(key).length > 0
                    ? `薄弱点：${topNames(key).join("、")}`
                    : "暂无薄弱点数据，将出该学科新题"}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => changeCount(key, -1)}
                  className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-300 text-lg text-slate-600 hover:bg-slate-50"
                  aria-label={`减少${SUBJECTS[key]}题量`}
                >
                  −
                </button>
                <span className="w-6 text-center text-base font-bold text-slate-900">{counts[key] || 0}</span>
                <button
                  type="button"
                  onClick={() => changeCount(key, 1)}
                  className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-300 text-lg text-slate-600 hover:bg-slate-50"
                  aria-label={`增加${SUBJECTS[key]}题量`}
                >
                  +
                </button>
              </div>
            </div>
          ))}
        </div>
        <div className="text-sm text-slate-500">
          合计 <span className="font-bold text-blue-600">{total}</span> 题，预计满分 {total * (Number(scorePerItem) || 0)} 分
        </div>
      </Card>

      <Card className="space-y-4">
        <div>
          <span className="mb-1.5 block text-sm font-medium text-slate-700">题目来源配比</span>
          <div className="grid gap-2 sm:grid-cols-3">
            {MIX_PRESETS.map((preset, index) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => setPresetIndex(index)}
                className={cx(
                  "rounded-xl border px-3 py-2 text-left transition",
                  presetIndex === index
                    ? "border-blue-500 bg-blue-50"
                    : "border-slate-200 bg-white hover:border-slate-300",
                )}
              >
                <div className="text-sm font-medium text-slate-800">{preset.label}</div>
                <div className="mt-0.5 text-xs text-slate-500">{preset.hint}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <Field label="难度">
            <select className={inputClass} value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
              <option value="auto">跟随错题难度（推荐）</option>
              <option value="2">偏简单</option>
              <option value="3">适中</option>
              <option value="4">偏难</option>
              <option value="5">挑战</option>
            </select>
          </Field>
          <Field label="建议用时（分钟）">
            <input
              type="number"
              min={10}
              max={120}
              className={inputClass}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
            />
          </Field>
          <Field label="每题分值">
            <input
              type="number"
              min={1}
              max={20}
              className={inputClass}
              value={scorePerItem}
              onChange={(e) => setScorePerItem(Number(e.target.value))}
            />
          </Field>
        </div>
      </Card>

      {error && <ErrorBox error={error} />}
      <div className="flex flex-wrap gap-2">
        <Button onClick={generate} disabled={busy}>
          {busy ? "正在创建…" : "生成周卷"}
        </Button>
        <Button variant="secondary" onClick={() => navigate("/quizzes")}>
          取消
        </Button>
      </div>
      <p className="text-xs text-slate-400">
        生成在后台进行：先按薄弱点排出卷面蓝本，再并发生成题目。完成后可预览、换题、打印或在线上作答。
      </p>
    </div>
  );
}
