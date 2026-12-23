import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiPatch, apiPost, errorMessage, UNAUTHORIZED_EVENT } from "../api";
import { fetchAuthStatus, logout } from "../auth";
import { Card, cx, ErrorBox, Loading, PageTitle, SubjectTabs } from "../components";
import type { KPRow, Meta } from "../types";
import { Button, Field, inputClass } from "../ui";

export default function Settings() {
  const queryClient = useQueryClient();
  const metaQuery = useQuery({ queryKey: ["meta"], queryFn: () => apiGet<Meta>("/api/meta") });
  const kpQuery = useQuery({ queryKey: ["kps"], queryFn: () => apiGet<KPRow[]>("/api/knowledge-points") });
  const authQuery = useQuery({ queryKey: ["auth-status"], queryFn: fetchAuthStatus });

  const [name, setName] = useState("");
  const [grade, setGrade] = useState("");
  const [studentMsg, setStudentMsg] = useState("");
  const [subject, setSubject] = useState("math");
  const [sourceId, setSourceId] = useState("");
  const [targetId, setTargetId] = useState("");
  const [mergeMsg, setMergeMsg] = useState("");
  const [authMsg, setAuthMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const studentId = metaQuery.data?.student.id;
  useEffect(() => {
    if (metaQuery.data) {
      setName(metaQuery.data.student.name);
      setGrade(metaQuery.data.student.grade);
    }
  }, [studentId]);

  const saveStudent = async () => {
    setBusy(true);
    setStudentMsg("");
    try {
      await apiPatch("/api/student", { name, grade });
      await queryClient.invalidateQueries({ queryKey: ["meta"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setStudentMsg("已保存");
    } catch (err) {
      setStudentMsg(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const mergeKps = async () => {
    if (!sourceId || !targetId) {
      setMergeMsg("请选择要合并的知识点和目标知识点");
      return;
    }
    if (sourceId === targetId) {
      setMergeMsg("不能合并到自身");
      return;
    }
    if (!window.confirm("确定把左边的知识点合并到右边吗？相关错题会一并迁移，原名称会记入别名。")) return;
    setBusy(true);
    setMergeMsg("");
    try {
      const res = await apiPost<{ name: string }>("/api/knowledge-points/merge", {
        source_id: Number(sourceId),
        target_id: Number(targetId),
      });
      await queryClient.invalidateQueries({ queryKey: ["kps"] });
      await queryClient.invalidateQueries({ queryKey: ["weakness"] });
      setMergeMsg(`已合并到「${res.name}」`);
      setSourceId("");
      setTargetId("");
    } catch (err) {
      setMergeMsg(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const signOut = async () => {
    if (!window.confirm("确定退出登录吗？退出后需要重新输入访问密码。")) return;
    setBusy(true);
    setAuthMsg("");
    try {
      await logout();
      queryClient.clear();
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    } catch (err) {
      setAuthMsg(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (metaQuery.isLoading) return <Loading />;
  if (metaQuery.error || !metaQuery.data) return <ErrorBox error={metaQuery.error || "加载失败"} />;

  const meta = metaQuery.data;
  const llm = meta.llm;
  const kps = (kpQuery.data || []).filter((kp) => kp.subject === subject && !kp.is_group);
  const groupName = (kp: KPRow) => (kpQuery.data || []).find((g) => g.id === kp.parent_id)?.name || "未分组";
  const groups = Array.from(new Set(kps.map(groupName)));

  return (
    <div className="space-y-4">
      <PageTitle title="设置" subtitle="模型配置、学生信息、知识点管理与安装说明" />

      <Card className="space-y-2">
        <h2 className="font-semibold text-slate-900">AI 模型</h2>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span
            className={cx(
              "rounded-full px-2.5 py-0.5 text-xs font-medium",
              llm.configured ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800",
            )}
          >
            {llm.configured ? "已配置真实模型" : "演示模式（占位内容）"}
          </span>
          <span className="text-slate-500">provider：{llm.provider}</span>
        </div>
        <div className="grid gap-1 text-sm text-slate-600 sm:grid-cols-3">
          <div>主模型（讲解/出题）：<code>{llm.models.main}</code></div>
          <div>快模型（分类/打标）：<code>{llm.models.fast}</code></div>
          <div>视觉模型（拍照识题）：<code>{llm.models.vision}</code></div>
        </div>
        <div className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
          <p className="font-medium text-slate-700">如何接入真实模型：</p>
          <ol className="mt-1 list-decimal space-y-1 pl-5">
            <li>复制仓库根目录的 <code>.env.example</code> 为 <code>.env</code></li>
            <li>填写 <code>OPENAI_API_KEY</code>（以及需要时的 <code>OPENAI_BASE_URL</code>）</li>
            <li>按需设置 <code>MODEL_MAIN / MODEL_FAST / MODEL_VISION</code>；拍照识题必须用支持图片的模型</li>
            <li>重启后端服务，回到本页看到「已配置真实模型」即生效</li>
          </ol>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="font-semibold text-slate-900">孩子信息</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="姓名 / 昵称">
            <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="年级" hint="选填，用于出题难度参考">
            <input className={inputClass} value={grade} onChange={(e) => setGrade(e.target.value)} placeholder="例如：五年级" />
          </Field>
        </div>
        <div className="flex items-center gap-2">
          <Button onClick={saveStudent} disabled={busy}>保存</Button>
          {studentMsg && <span className="text-sm text-slate-500">{studentMsg}</span>}
        </div>
      </Card>

      <Card className="space-y-3">
        <div>
          <h2 className="font-semibold text-slate-900">知识点管理</h2>
          <p className="mt-1 text-sm text-slate-500">
            新知识点由 AI 打标签时自动创建，可在下面把重复的合并到标准知识点（原名称会记入别名，后续自动匹配）。
          </p>
        </div>
        <SubjectTabs
          value={subject}
          onChange={(v) => {
            setSubject(v);
            setSourceId("");
            setTargetId("");
          }}
          allowAll={false}
        />
        <div className="grid gap-2 sm:grid-cols-2">
          <Field label="要合并的知识点（来源）">
            <select className={inputClass} value={sourceId} onChange={(e) => setSourceId(e.target.value)}>
              <option value="">请选择…</option>
              {kps.map((kp) => (
                <option key={kp.id} value={kp.id}>
                  {kp.name}（{kp.usage_count} 道错题）
                </option>
              ))}
            </select>
          </Field>
          <Field label="合并到（目标）">
            <select className={inputClass} value={targetId} onChange={(e) => setTargetId(e.target.value)}>
              <option value="">请选择…</option>
              {kps.map((kp) => (
                <option key={kp.id} value={kp.id}>
                  {kp.name}（{kp.usage_count} 道错题）
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={mergeKps} disabled={busy}>
            合并知识点
          </Button>
          {mergeMsg && <span className="text-sm text-slate-500">{mergeMsg}</span>}
        </div>
        <div className="max-h-72 space-y-3 overflow-y-auto rounded-xl bg-slate-50 p-3">
          {groups.map((group) => (
            <div key={group}>
              <div className="mb-1 text-xs font-medium text-slate-400">{group}</div>
              <div className="flex flex-wrap gap-1.5">
                {kps
                  .filter((kp) => groupName(kp) === group)
                  .map((kp) => (
                    <span
                      key={kp.id}
                      className={cx(
                        "rounded-full border px-2.5 py-0.5 text-xs",
                        kp.usage_count > 0
                          ? "border-blue-200 bg-white text-blue-700"
                          : "border-slate-200 bg-white text-slate-500",
                      )}
                    >
                      {kp.name}
                      {kp.usage_count > 0 ? ` · ${kp.usage_count}` : ""}
                    </span>
                  ))}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card className="space-y-2 text-sm text-slate-600">
        <h2 className="font-semibold text-slate-900">访问与安全</h2>
        {authQuery.data?.auth_required ? (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                已开启访问保护
              </span>
              <span className="text-slate-500">
                需要输入访问密码才能使用，登录有效期 {authQuery.data.session_ttl_days ?? 30} 天
              </span>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="secondary" onClick={signOut} disabled={busy}>
                退出登录
              </Button>
              {authMsg && <span className="text-slate-500">{authMsg}</span>}
            </div>
            <p className="text-xs text-slate-400">
              忘记密码：修改 .env 里的 <code>ACCESS_PASSWORD</code> 后重启服务即可，所有设备需要重新登录。
            </p>
          </>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                未开启访问保护
              </span>
              <span className="text-slate-500">仅适合本机 / 家庭局域网使用，不要直接暴露到公网</span>
            </div>
            <p>
              要让手机流量也能访问，请先开启访问保护：运行 <code>scripts/enable-public.ps1</code>（Windows）或{" "}
              <code>scripts/enable-public.sh</code>（Ubuntu），再按 README「公网访问」配置 Cloudflare Tunnel /
              Tailscale Funnel / Caddy 任一种方式。
            </p>
          </>
        )}
      </Card>

      <Card className="space-y-2 text-sm text-slate-600">
        <h2 className="font-semibold text-slate-900">安装到手机 / 平板</h2>
        <p>· iPhone（Safari）：打开本站 → 分享按钮 → 「添加到主屏幕」</p>
        <p>· 小米平板 / 安卓（Chrome 或 Edge）：打开本站 → 菜单 → 「安装应用」或「添加到主屏幕」</p>
        <p className="text-xs text-slate-400">
          提示：完整 PWA（离线缓存、全屏）需要 HTTPS；家庭局域网可先用 HTTP 快捷方式，或参考 README 用 Tailscale / Caddy 提供 HTTPS。
        </p>
      </Card>

      <Card className="space-y-1 text-sm text-slate-600">
        <h2 className="font-semibold text-slate-900">数据与备份</h2>
        <p>
          所有数据（SQLite 数据库与错题图片）都在仓库根目录的 <code>data/</code> 文件夹内，不会提交到 Git。
        </p>
        <p>
          备份：停止服务后复制整个 <code>data/</code> 目录（以及 <code>.env</code>）即可。
        </p>
      </Card>
    </div>
  );
}
