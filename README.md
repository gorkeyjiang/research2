# 错题学习助手（v0.1）

给孩子的错题管理智能体：**错题入库 → 按学科分类 → 薄弱点分析 → AI 讲解与追问 → 出周卷（打印或在线作答）**。
后端跑在家里的 Windows 电脑或 NAS 上，前端是 **PWA**，可安装到小米平板和 iPhone。

- 四个学科：语文 `chinese`、数学 `math`、英语 `english`、自然科学 `science`
- 模型走 OpenAI 兼容接口（OpenAI / 通义千问 / DeepSeek / 智谱 / OpenRouter 等均可），模型分三级：`MODEL_MAIN`（讲解/出题/批改）、`MODEL_FAST`（分类/打标签）、`MODEL_VISION`（拍照识题）
- **未配置 API Key 时自动进入「演示模式」**：全流程可跑通，但识别/讲解/出题是占位内容（界面会明确标注），方便先验收和开发
- 数据全部在本地：SQLite（`data/app.db`）+ 上传图片（`data/uploads/`），`data/` 不进 Git

## 功能清单

| 模块 | 说明 |
| --- | --- |
| 错题入库 | 手机拍照 / 相册选图（支持 HEIC）/ 粘贴文字 → AI 识别题目、选项、学生答案、正确答案、学科、错因、知识点；人工核对后保存 |
| 学科分类 | 语文 / 数学 / 英语 / 自然科学，列表页学科 Tab + 状态/关键词筛选 |
| 错题详情 | 题目、答案对照、知识点标签、原题图片、重做记录（做对/半对/做错；连续做对 2 次自动「已掌握」） |
| AI 讲解 | 三种讲法：标准讲解 / 引导式讲解 / 更简单的讲法；流式输出；公式用 KaTeX 渲染（兼容 `$...$`、`$$...$$` 以及模型常输出的 `\(...\)`、`\[...\]` 定界符）；同一讲法缓存复用 |
| 追问 | 围绕当前错题的多轮对话（苏格拉底式），快捷问题按钮，历史记录落库 |
| 薄弱点分析 | 确定性统计算法（错题新鲜度半衰期 14 天 × 难度 × 主/次知识点，重做错加分、做对减分）→ 薄弱度 0–100 排序、近 8 周趋势图、文字建议 |
| 周卷 | 按各学科题量 + 来源配比（错题重做 / 错题变式 / 新题）并发生成；后台生成 + 进度条；单题「换一题」；A4 打印试卷 / 答案版（公式用本地 KaTeX 渲染，离线可用）；在线作答后自动批改并把错题回写错题本 |
| 设置 | 模型状态、孩子信息、知识点合并（重复知识点迁移 + 记别名）、PWA 安装说明、备份说明 |

## 快速开始（Windows 本机）

**一键启动**（首次会自动建 `.venv`、装依赖、构建前端）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
```

然后打开 <http://localhost:8000>（手机/平板访问 `http://<本机局域网IP>:8000`）。

手动步骤（等价）：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
cd frontend
npm.cmd install
npm.cmd run build
cd ..
.\.venv\Scripts\python -m research_agent.server --host 0.0.0.0 --port 8000
```

> PowerShell 里 `npm` 可能被执行策略拦截，请用 `npm.cmd`。
> 前端开发模式：`cd frontend; npm.cmd run dev`（5173 端口，`/api` 与 `/uploads` 自动代理到 8000）。

## 平板 / 手机局域网访问（同一 Wi-Fi）

1. **启动后端**：`powershell -ExecutionPolicy Bypass -File scripts\run.ps1`。后端默认监听 `0.0.0.0:8000`，启动时脚本会探测在线网卡并直接打印可用地址，例如：

   ```
   错题学习助手已启动：
     本机访问     http://localhost:8000
     平板/手机    http://192.168.2.129:8000   （需连同一个 Wi-Fi / 局域网）
   ```

2. **放行 Windows 防火墙（只需做一次）**：右键「终端 / Windows PowerShell」→「以管理员身份运行」，执行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\Users\J\Work\research2\scripts\allow-lan.ps1
   ```

   脚本会添加一条入站规则 `MistakeTutor TCP 8000`（仅「专用网络」+「仅本网段」生效，其他网络不放行）；移除规则加 `-Remove`。
   > 服务用 `.venv` 里的 Python 启动，和系统 Python 是不同程序，所以 Windows 首次弹出的「允许访问」即使点了确定也未必覆盖；用计划任务/隐藏窗口启动时更是不会弹窗，因此统一用这个脚本最稳。

3. **平板 / 手机打开** `http://<电脑局域网IP>:8000`（要和电脑连同一个 Wi-Fi，不要连到「访客网络」）。
4. **添加到桌面**：安卓 Chrome/Edge 菜单 →「安装应用」/「添加到主屏幕」；iPhone Safari → 分享 →「添加到主屏幕」。
5. **固定 IP（建议）**：`192.168.x.x` 由路由器 DHCP 分配，重启后可能变。到路由器管理页给电脑做「DHCP 静态分配 / IP 绑定」，以后地址固定不变。
6. 服务只在家内网使用时**不需要**公网暴露；出门在外要用再考虑 Tailscale（见方案 C）。

**打不开时的排查顺序**

- 平板/手机和电脑是否在同一网段（IP 前三段一致，如都是 `192.168.2.x`）
- 电脑当前在线的网卡：`ipconfig` 看「已连接（Up）」的那块网卡的 IPv4（脚本只列在线网卡；WLAN 断开时不会列）
- 防火墙是否放行：跑一次上面的 `allow-lan.ps1`；规则只对「专用网络」生效，若 Windows 把当前网络识别成「公用」，到 设置 → 网络和 Internet → 当前 Wi-Fi/以太网 → 属性 里改成「专用」
- 路由器是否开了「AP 隔离 / 客户端隔离」（访客网络常见）：关闭，或改用主网络
- 先在电脑上访问 `http://<局域网IP>:8000` 自测：电脑自己能开 → 服务没问题，只是平板到电脑的链路被拦（防火墙/AP 隔离）；电脑自己都打不开 → 看启动脚本报错

## 配置模型

编辑仓库根目录的 `.env`（已由 `.env.example` 复制生成，且已被 `.gitignore` 忽略）：

```ini
LLM_PROVIDER=auto              # auto / openai / fake（强制演示模式）
OPENAI_API_KEY=sk-xxx
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_MAIN=gpt-4o-mini         # 讲解 / 出题 / 批改
MODEL_FAST=gpt-4o-mini         # 学科分类 / 知识点打标签
MODEL_VISION=gpt-4o-mini       # 拍照识题（必须支持图片）
STUDENT_NAME=小朋友
STUDENT_GRADE=五年级
```

其他模型示例：

| 平台 | OPENAI_BASE_URL | MODEL_MAIN / FAST / VISION |
| --- | --- | --- |
| 通义千问（DashScope 兼容模式） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-max` / `qwen-turbo` / `qwen-vl-max` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` / `deepseek-chat` / 需另配支持视觉的模型 |
| 智谱 GLM | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-plus` / `glm-4-flash` / `glm-4v-plus` |

改完 `.env` 后**重启服务**，在「设置」页看到「已配置真实模型」即生效。

## 使用流程（家长 / 孩子）

1. **录入错题**：首页「+ 录入错题」→ 拍照或从相册选图（可加文字）→「✨ AI 识别并整理」→ 核对学科、错因、知识点、答案解析 → 保存
2. **看讲解**：错题详情页选讲法 →「生成讲解」；孩子不懂就点快捷问题或自己提问追问
3. **标记重做**：遮住答案重做一遍，点「做对了 / 半对 / 做错了」，连续做对 2 次自动变为「已掌握」
4. **看薄弱点**：薄弱点页按学科看薄弱度排行、趋势和建议；点「查看相关错题」
5. **出周卷**：新建周卷 → 调各学科题量和来源配比 → 后台生成 → 预览/换题 → 「打印试卷（A4）」或「开始作答」在线提交，错题自动回写
6. **设置**：孩子姓名年级、知识点合并、模型与安装说明

## 目录结构

```
├─ src/research_agent/
│  ├─ api/main.py          FastAPI 应用（API + 静态托管 + SPA 回退）
│  ├─ api/routes/          meta / mistakes / weakness / quizzes 路由
│  ├─ agent/               LangGraph 工作流：ingest（识题→分类→打标）、explain、quiz（蓝本→并发生成）
│  ├─ tools/               LLM 工具：extract_question、classify_subject、tag_knowledge_points、
│  │                       explain_mistake、tutor_chat、quiz_item、grade_submission
│  ├─ llm/client.py        OpenAI 兼容客户端（JSON 模式、流式、容错重试、用量记录）+ fake.py 演示模式
│  ├─ services/            mistakes（CRUD/重做/知识点合并）、images（HEIC→JPEG 压缩）、weakness（统计算法）、quizzes（周卷/批改/打印）
│  ├─ db/                  SQLAlchemy 2.0 模型、种子知识点树（4 学科共 200+ 知识点）
│  ├─ schemas.py / constants.py / settings.py / server.py
├─ frontend/               React 19 + Vite + TypeScript + Tailwind 4 + PWA
│  ├─ src/pages/           Dashboard、MistakeList/New/Detail、Weakness、QuizList/New/Detail/Take、Settings
│  ├─ src/                 api.ts、types.ts、constants.ts、MistakeForm、ExplainPanel、TutorPanel、QuizItemCard、DetailView、弱图表组件
│  └─ public/              PWA 图标、favicon
├─ tests/                  pytest（演示模式跑通全部 API 链路）
├─ scripts/                run.ps1（一键启动）、install-service.ps1（计划任务自启）、backup.ps1（备份）、make_icons.py、smoke_test.py
├─ Dockerfile / docker-compose.yml
└─ .env.example
```

## 部署

### 方案 A：Windows 原生（本机即可用）

- 一键启动：`scripts\run.ps1`
- 开机/登录自启：`powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1`（注册名为 `MistakeTutor` 的计划任务，登录后隐藏窗口启动；`-Remove` 移除）
- 也可以用 NSSM 注册为 Windows 服务：`nssm install MistakeTutor "powershell.exe" "-NoProfile -ExecutionPolicy Bypass -File <仓库路径>\scripts\run.ps1 -SkipBuild -Port 8000"`
- 备份：`powershell -ExecutionPolicy Bypass -File scripts\backup.ps1`（把 `data/` 和 `.env` 打包到 `backups/*.zip`）

### 方案 B：NAS Docker Compose

```bash
cp .env.example .env   # 填好 API Key
docker compose up -d --build
# 访问 http://<NAS IP>:8000
```

- `docker-compose.yml` 把 `./data` 挂载到容器 `/app/data`，镜像内已包含构建好的前端
- SQLite 要求**单容器单进程写**：不要开多副本，也不要把 `data/` 放到 SMB/NFS 共享上
- 镜像基于 `python:3.13-slim`（amd64/arm64 均有 wheel），不依赖 torch

### 方案 C：手机 / 平板安装为 PWA

- **iPhone（Safari）**：打开站点 → 分享 → 「添加到主屏幕」
- **小米平板 / 安卓（Chrome / Edge）**：打开站点 → 菜单 → 「安装应用」/「添加到主屏幕」
- 阶段一：局域网 HTTP 即可用（快捷方式形式，功能完整）
- 想要完整 PWA（离线壳、独立窗口、Service Worker）：需要 HTTPS，两种简单做法：
  1. **Tailscale + MagicDNS HTTPS**（推荐）：电脑/NAS 与手机装 Tailscale，开启 HTTPS 证书，站点地址变为 `https://<机器名>.<tailnet>.ts.net`
  2. **Caddy + mkcert**：局域网自签证书反代 `http://127.0.0.1:8000`，在手机/平板上信任根证书
- 公网暴露前请至少加一层登录（v0.2 计划内置 PIN 登录）

## 数据模型（SQLite）

`students`、`knowledge_points`（含 `parent_id` 两级分类 + `aliases` 别名）、`mistakes`、`mistake_kps`、`explanations`、`tutor_messages`、`attempts`、`weakness_snapshots`、`quiz_papers`、`quiz_sections`、`quiz_items`、`quiz_attempts`、`llm_runs`

## API 一览（前缀 `/api`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health`、`/meta`、`/dashboard` | 健康检查、配置与字典、首页汇总 |
| PATCH | `/student` | 修改孩子姓名/年级 |
| GET/POST | `/knowledge-points`、`/knowledge-points/merge` | 知识点（含使用次数）、合并重复知识点 |
| POST | `/mistakes/extract`（multipart） | 图片/文字 → 识题草稿（含学科、知识点建议） |
| GET/POST | `/mistakes` | 列表（subject/status/reason/q/kp_id/date 过滤）、新建 |
| GET/PATCH/DELETE | `/mistakes/{id}` | 详情（含讲解、追问历史）、编辑、删除 |
| POST | `/mistakes/{id}/attempts` | 记录重做结果（correct/partial/wrong） |
| POST | `/mistakes/{id}/explain` | 流式讲解（SSE，`mode` + `force`） |
| GET/POST | `/mistakes/{id}/tutor` | 追问历史 / 流式追问（SSE） |
| GET | `/weakness?days=30&subject=`、POST `/weakness/refresh` | 薄弱点分析 / 保存快照 |
| POST | `/quizzes/generate?wait=true` | 生成周卷（默认后台任务；`wait=true` 同步等待） |
| GET | `/quizzes`、`/quizzes/{id}`、`/quizzes/{id}/progress` | 周卷列表、详情、生成进度 |
| PATCH | `/quizzes/{id}/items/{item_id}` | 编辑单题 |
| POST | `/quizzes/{id}/items/{item_id}/regenerate` | 换一题 |
| POST | `/quizzes/{id}/submit` | 提交答案：批改 + 错题回写 |
| POST/DELETE | `/quizzes/{id}/retry`、`/quizzes/{id}` | 失败重试、删除 |
| GET | `/quizzes/{id}/print?part=paper\|answer` | A4 打印页（试卷版 / 答案版） |

接口文档：运行后访问 `/docs`。

## 测试

```powershell
python -m pytest -q                      # 9 个 API 链路测试（演示模式，临时数据目录）
python scripts\run.ps1                   # 启动后另开一个终端：
python scripts\smoke_test.py http://127.0.0.1:8000   # 真实进程 + 前端静态托管的端到端冒烟测试
```

## 里程碑进度

- **v0.1（当前）**：M0 骨架 + M1 入库分类 + M2 讲解追问 + M3 薄弱点 + M4 周卷（打印/在线）+ M5 基础部署（Windows 脚本、Docker、PWA 清单与 Service Worker）
- **v0.2 计划**：PIN 登录、数学题 sympy 验算、周卷题目手动编辑 UI、知识点树自定义增删、图片裁剪/多图拼接、导出错题 PDF、薄弱点周报推送
- **v0.3 计划**：离线队列（PWA 后台同步）、家长端统计周报、按孩子年级自动筛选知识点、语音朗读讲解

## 注意事项

- 演示模式下所有 AI 输出均为占位内容，页面会显示「演示模式」提示，不会冒充真实结果
- 拍照识题结果**必须人工核对**（尤其是手写答案和公式）；正确答案缺失时，讲解会说明是模型推导
- 生成题（变式/新题）由模型产生，打印前建议快速过一遍答案；v0.2 起会对数学题做符号验算
- API Key 只放在 `.env`，不要提交；`data/` 含孩子学习数据，同理
- 界面与 A4 打印页都使用本地 KaTeX（`frontend/public/katex/`，不需要联网）：讲解 / 追问 / 解析里的 `\(...\)`、`\[...\]` 会在展示时由 `frontend/src/math.ts` 自动改写为 remark-math 认识的 `$...$`、`$$...$$`；A4 打印页由后端 `services/quizzes.py` 的 `PRINT_MATH_SCRIPT` 用同一套本地 KaTeX 渲染。升级 `katex` 依赖后请把 `frontend/node_modules/katex/dist` 下的 `katex.min.css`、`katex.min.js`、`contrib/auto-render.min.js`、`fonts/*.woff2` 重新拷到 `frontend/public/katex/`
