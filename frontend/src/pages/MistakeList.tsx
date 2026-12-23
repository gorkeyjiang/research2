import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { apiGet } from "../api";
import { Card, cx, Empty, ErrorBox, InlineMath, Loading, PageTitle, StatusBadge, SubjectBadge, SubjectTabs, Tag } from "../components";
import { formatDate, REASONS, STATUSES } from "../constants";
import type { Mistake } from "../types";
import { Button, inputClass } from "../ui";

export default function MistakeList() {
  const [searchParams, setSearchParams] = useSearchParams();
  const subject = searchParams.get("subject") ?? "";
  const kpId = searchParams.get("kp_id") ?? "";
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [qInput, setQInput] = useState("");

  const params = new URLSearchParams();
  if (subject) params.set("subject", subject);
  if (kpId) params.set("kp_id", kpId);
  if (status) params.set("status", status);
  if (q) params.set("q", q);
  const query = params.toString();

  const { data, isLoading, error } = useQuery({
    queryKey: ["mistakes", query],
    queryFn: () => apiGet<Mistake[]>(`/api/mistakes${query ? `?${query}` : ""}`),
  });

  const setSubject = (value: string) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set("subject", value);
    else next.delete("subject");
    next.delete("kp_id");
    setSearchParams(next, { replace: true });
  };

  const clearKp = () => {
    const next = new URLSearchParams(searchParams);
    next.delete("kp_id");
    setSearchParams(next, { replace: true });
  };

  return (
    <div className="space-y-3">
      <PageTitle
        title="错题本"
        subtitle="按学科分类查看错题，点击进入详情看讲解"
        right={
          <Link to="/mistakes/new">
            <Button>+ 录入错题</Button>
          </Link>
        }
      />
      <SubjectTabs value={subject} onChange={setSubject} />

      <div className="flex flex-wrap gap-2">
        <form
          className="flex min-w-52 flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setQ(qInput.trim());
          }}
        >
          <input
            className={inputClass}
            placeholder="搜索题目关键词"
            value={qInput}
            onChange={(e) => setQInput(e.target.value)}
          />
          <Button type="submit" variant="secondary">
            搜索
          </Button>
        </form>
        <select
          className={cx(inputClass, "w-auto")}
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="">全部状态</option>
          {Object.entries(STATUSES).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {kpId && (
        <div className="flex items-center gap-2 text-sm text-slate-600">
          <Tag>仅看知识点 #{kpId}</Tag>
          <button type="button" className="text-blue-600" onClick={clearKp}>
            清除
          </button>
        </div>
      )}

      {isLoading ? (
        <Loading />
      ) : error ? (
        <ErrorBox error={error} />
      ) : !data || data.length === 0 ? (
        <Empty
          title="没有符合条件的错题"
          hint="换个筛选条件，或录入一道新错题。"
          action={
            <Link to="/mistakes/new">
              <Button>+ 录入错题</Button>
            </Link>
          }
        />
      ) : (
        <ul className="space-y-2.5">
          {data.map((m) => (
            <li key={m.id}>
              <Link to={`/mistakes/${m.id}`} className="block">
                <Card className="transition hover:border-blue-300 hover:shadow">
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <SubjectBadge subject={m.subject} />
                    <StatusBadge status={m.status} />
                    <Tag>{REASONS[m.error_reason] ?? m.error_reason}</Tag>
                    {m.knowledge_points.map((kp) => (
                      <Tag key={kp.id}>{kp.name}</Tag>
                    ))}
                    <span className="ml-auto text-xs text-slate-400">{formatDate(m.occurred_on)}</span>
                  </div>
                  <div className="line-clamp-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
                    {m.question_text ? <InlineMath text={m.question_text} /> : "（图片题目，点击查看）"}
                  </div>
                  {m.images.length > 0 && (
                    <div className="mt-1.5 text-xs text-slate-400">📷 {m.images.length} 张图片</div>
                  )}
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
