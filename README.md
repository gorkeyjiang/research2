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
| 设置 | 模型状态、孩子信息、知识点合并（重复知识点迁移 + 记别名）、访问与安全、PWA 安装说明、备份说明 |
| 访问保护 | 可选开启公网模式：单密码登录（HMAC 签名会话 cookie，默认 30 天免登录），接口 / 图片 / 接口文档全部保护；默认关闭，本机用法不变 |

## 快速开始（Windows / Ubuntu 通用）

**一键启动**（首次会自动建 `.venv`、装依赖、构建前端，之后直接启动；两端行为完全一致，逻辑都在 `scripts/run.py` 里）：

```powershell
# Windows（PowerShell）
powershell -ExecutionPolicy Bypass -File scripts\run.ps1
# 或双击 / cmd：scripts\run.bat
```

```bash
# Ubuntu（或 WSL / Git Bash）
./scripts/run.sh
```

可选参数（两种入口都支持）：`--port 8080`、`--host 127.0.0.1`、`--skip-build`、`--build-only`、`--reload`；Windows 写法为 `-Port 8080`、`-HostAddress 127.0.0.1`、`-SkipBuild`、`-BuildOnly`、`-Reload`。

然后打开 <http://localhost:8000>（手机/平板访问 `http://<本机局域网IP>:8000`，启动脚本会直接把可用地址打印出来）。

前置条件：

- Python **3.11+**（Windows 到 <https://www.python.org> 安装；Ubuntu 24.04 自带 3.12，22.04 自带 3.10，需要另装：
  `sudo apt update && sudo apt install -y python3.12 python3.12-venv`，或先 `sudo add-apt-repository ppa:deadsnakes/ppa`）
- Node **20.19+ 或 22.12+**（仅构建前端时需要；已有 `frontend/dist` 时可加 `--skip-build` 跳过）
- Ubuntu 额外需要 `python3-venv`（`sudo apt install -y python3-venv`），个别依赖要编译时装 `python3-dev build-essential`

手动步骤（等价）：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .        # Windows: .venv\Scripts\python -m pip install -e .
cd frontend && npm install && npm run build && cd ..
PYTHONPATH=src .venv/bin/python -m research_agent.server --host 0.0.0.0 --port 8000
```

> PowerShell 里 `npm` 可能被执行策略拦截，请用 `npm.cmd`。
> 前端开发模式：`cd frontend; npm.cmd run dev`（5173 端口，`/api` 与 `/uploads` 自动代理到 8000）。
> 同一个仓库在 Windows 和 Ubuntu/WSL 之间来回用时 `.venv` 不通用（`.venv` 不进 Git），启动脚本会自动发现并重建。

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

   Ubuntu 上等价操作：`./scripts/allow-lan.sh`（等价 `sudo ufw allow 8000/tcp`，移除加 `--remove`；脚本会顺带打印本机可用地址）。

3. **平板 / 手机打开** `http://<电脑局域网IP>:8000`（要和电脑连同一个 Wi-Fi，不要连到「访客网络」）。
4. **添加到桌面**：安卓 Chrome/Edge 菜单 →「安装应用」/「添加到主屏幕」；iPhone Safari → 分享 →「添加到主屏幕」。
5. **固定 IP（建议）**：`192.168.x.x` 由路由器 DHCP 分配，重启后可能变。到路由器管理页给电脑做「DHCP 静态分配 / IP 绑定」，以后地址固定不变。
6. 服务只在家内网使用时**不需要**公网暴露；出门在外要用，见下面「公网访问」。

**打不开时的排查顺序**

- 平板/手机和电脑是否在同一网段（IP 前三段一致，如都是 `192.168.2.x`）
- 电脑当前在线的网卡：`ipconfig` 看「已连接（Up）」的那块网卡的 IPv4（脚本只列在线网卡；WLAN 断开时不会列）
- 防火墙是否放行：跑一次上面的 `allow-lan.ps1`；规则只对「专用网络」生效，若 Windows 把当前网络识别成「公用」，到 设置 → 网络和 Internet → 当前 Wi-Fi/以太网 → 属性 里改成「专用」
- 路由器是否开了「AP 隔离 / 客户端隔离」（访客网络常见）：关闭，或改用主网络
- 先在电脑上访问 `http://<局域网IP>:8000` 自测：电脑自己能开 → 服务没问题，只是平板到电脑的链路被拦（防火墙/AP 隔离）；电脑自己都打不开 → 看启动脚本报错

## 公网访问（出门在外 / 手机流量也能用）

> 顺序很重要：**先开登录保护，再开公网入口**。没开保护就把端口暴露出去，等于把孩子的错题和 API Key 交给全网。

### 第 1 步：开启访问保护（必做）

```powershell
# Windows：自动生成 10 位密码并写入 .env
powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1
# 指定自己的密码（至少 6 位）
powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1 -Password "my-secret"
# 关闭保护
powershell -ExecutionPolicy Bypass -File scripts\enable-public.ps1 -Disable
```

```bash
# Ubuntu
./scripts/enable-public.sh
./scripts/enable-public.sh --password "my-secret"
./scripts/enable-public.sh --disable
```

脚本只改 `.env` 里的 `PUBLIC_ACCESS` / `ACCESS_PASSWORD` 两行，其余配置（API Key 等）原样保留；也可以手动编辑 `.env`：

```ini
PUBLIC_ACCESS=true
ACCESS_PASSWORD=你的密码
SESSION_TTL_DAYS=30        # 登录有效期（天），默认 30
SESSION_SECRET=            # 留空则用密码派生；填了可在不改密码的情况下让所有旧登录失效
```

开启后**重启服务**即生效：

- 所有 `/api/*`（`/api/health`、`/api/auth/*` 除外）、`/uploads/*`、`/docs`、`/redoc`、`/openapi.json` 都需要登录，未登录返回 401
- 前端页面本身仍可打开，但只会显示登录页；登录后靠 `HttpOnly` + `SameSite=Lax` 的会话 cookie 保持（HTTPS 下自动加 `Secure`）
- 会话是 HMAC-SHA256 签名的无状态 token（不落库），改 `ACCESS_PASSWORD` 或 `SESSION_SECRET` 会让所有设备立刻下线；重启服务不需要重新登录
- 同一 IP 10 分钟内输错 5 次密码 → 返回 429，需要等窗口期过去
- `PUBLIC_ACCESS=true` 但没填 `ACCESS_PASSWORD` 时，后端会**拒绝启动**并提示，避免「裸奔」上线
- 默认关闭（`PUBLIC_ACCESS=false`）时，本机 / 局域网用法与以前完全一样，不需要登录

### 第 2 步：三选一，把服务接到公网

共同前提：后端照常启动（`scripts\run.ps1` / `./scripts/run.sh`），本机 `http://localhost:8000` 能打开，并且已做完第 1 步。

#### 方式一：Cloudflare Tunnel（推荐：免开端口、自带 HTTPS、家用宽带可用）

没有公网 IP、运营商封了 80/443 也能用，免费；流量经 Cloudflare 中转。

```bash
# 安装 cloudflared：Ubuntu 用下面命令；Windows 用 winget install --id Cloudflare.cloudflared
curl -fsSL https://pkg.cloudflare.com/cloudflared/install.sh | sudo bash
cloudflared tunnel login                       # 浏览器授权，选你的域名
cloudflared tunnel create mistake-tutor        # 记下输出的 Tunnel ID
cloudflared tunnel route dns mistake-tutor edu.example.com   # 子域名指向隧道
```

把 `deploy/cloudflared/config.yml.example` 复制为 `~/.cloudflared/config.yml`，替换 `<TUNNEL_ID>` 与 `<YOUR_DOMAIN>`，然后：

```bash
cloudflared tunnel run mistake-tutor           # 前台试跑
sudo cloudflared service install               # 没问题后装成服务常驻（Windows 用 cloudflared service install）
```

- 浏览器打开 `https://edu.example.com`，用第 1 步的密码登录
- 喜欢 Docker 的话用 `deploy/docker-compose.public.yml`（app + cloudflared 两个容器、Token 方式），用法见该文件头部注释
- 想再收紧一层：Cloudflare Zero Trust → Access → Applications 给这个域名加邮箱验证码 / Google 登录（双保险）
- 讲解 / 追问是 SSE 流式输出，Cloudflare 默认不缓冲，无需额外配置

#### 方式二：Tailscale Funnel（不想买域名时最省事）

Tailscale 会给每台设备一个 `https://<机器名>.<tailnet>.ts.net` 地址；Funnel 把本机端口发布到这个地址（需在 Tailscale 后台允许 Funnel）。

```bash
tailscale up
tailscale serve 8000         # 仅 tailnet 内设备可访问（更安全）
tailscale funnel 8000        # 发布到公网：https://<机器名>.<tailnet>.ts.net
tailscale funnel status      # 查看；关闭：tailscale funnel 8000 off
```

- 手机装 Tailscale 并登录同一账号时，走内网地址更快；`funnel` 给没装客户端的设备（如送给老师的链接）
- Funnel 只走 HTTPS（443/8443/10000），无需再配 Caddy

#### 方式三：Caddy 反向代理 + 端口映射 / 公网 IP / DDNS（自有域名，完全自控）

适合有公网 IP（家用宽带或 VPS / 云服务器）、希望自己掌控流量的场景。

1. 域名 A/AAAA 记录指向你的公网 IP（家用宽带 IP 会变：用路由器 DDNS 或 Cloudflare DNS 的 DDNS 客户端）
2. 路由器把外网 `443`、`80` 转发到这台机器的 `443`、`80`；云服务器则改安全组
3. 放行本机防火墙：Ubuntu `./scripts/allow-lan.sh --port 443`；Windows 用「高级安全 Windows 防火墙」或 `scripts\allow-lan.ps1 -Port 443`
4. 安装并套用示例配置：

```bash
sudo apt install -y caddy
sudo cp deploy/Caddyfile /etc/caddy/Caddyfile     # 把 YOUR_DOMAIN 改成你的域名
sudo systemctl reload caddy
```

- `deploy/Caddyfile` 里的 `flush_interval -1` 是给 SSE 流式输出用的，**必须保留**，否则讲解 / 追问要等整段生成完才显示
- 后端只让 Caddy 在本机访问即可，不要同时在路由器上映射 8000
- 反向代理会传 `X-Forwarded-Proto`，后端据此给 cookie 加 `Secure`；客户端真实 IP 取 `X-Forwarded-For`

### 第 3 步：手机 / 平板安装成正式 PWA

有了 HTTPS（上面三种方式都有），PWA 才是完整形态：

- **iPhone（Safari）**：打开 `https://你的域名` → 分享 →「添加到主屏幕」
- **安卓 / 小米平板（Chrome / Edge）**：打开后菜单 →「安装应用」/「添加到主屏幕」
- 首次打开会要求输入访问密码，之后 30 天内免登录（`SESSION_TTL_DAYS` 可调）
- 「设置 → 访问与安全」可以看到当前是否开启保护，也可以在那里退出登录

### 安全检查清单（对外之前逐条确认）

- [ ] `.env` 里 `PUBLIC_ACCESS=true` 且 `ACCESS_PASSWORD` 是强密码（≥8 位、字母 + 数字，别用生日 / 姓名拼音）
- [ ] 重启后未登录访问 `https://你的域名/api/mistakes` 返回 401，打开首页只看到登录页
- [ ] 后端 8000 端口**没有**直接映射到公网（只经隧道 / 反向代理进入）
- [ ] `.env` 与 `data/` 不进 Git（默认已在 `.gitignore`），备份文件也别丢到公开网盘
- [ ] Windows 防火墙规则只放行「专用网络 + 本网段」；服务器 `ufw status` 只开必要端口
- [ ] 不用了就停掉隧道 / 端口映射，或 `enable-public.* -Disable` 关掉保护并重启
- [ ] 云模型后台设置用量上限 / 预算提醒，避免 Key 被滥用刷额度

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
│  ├─ api/routes/          meta / auth / mistakes / weakness / quizzes 路由（auth = 登录 / 退出 / 状态）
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
├─ tests/                  pytest（演示模式跑通全部 API 链路 + 公网登录保护）
├─ scripts/                run.py（跨平台启动核心）+ run.ps1 / run.sh / run.bat（Windows / Ubuntu / cmd 入口）、
│                          enable-public.ps1/.sh（公网登录保护开关）、allow-lan.ps1/.sh（放行端口）、
│                          install-service.ps1/.sh（自启：计划任务 / systemd 用户服务）、backup.ps1/.sh、make_icons.py、smoke_test.py
├─ deploy/                 Caddyfile、cloudflared 配置示例、docker-compose.public.yml（公网部署）
├─ Dockerfile / docker-compose.yml
├─ .gitattributes          统一换行：*.sh 永远 LF，*.ps1/*.bat 为 CRLF
└─ .env.example
```

## 部署

### 方案 A：Windows 原生（本机即可用）

- 一键启动：`scripts\run.ps1`
- 开机/登录自启：`powershell -ExecutionPolicy Bypass -File scripts\install-service.ps1`（注册名为 `MistakeTutor` 的计划任务，登录后隐藏窗口启动；`-Remove` 移除）
- 也可以用 NSSM 注册为 Windows 服务：`nssm install MistakeTutor "powershell.exe" "-NoProfile -ExecutionPolicy Bypass -File <仓库路径>\scripts\run.ps1 -SkipBuild -Port 8000"`
- 备份：`powershell -ExecutionPolicy Bypass -File scripts\backup.ps1`（把 `data/` 和 `.env` 打包到 `backups/*.zip`）

### 方案 B：Ubuntu 原生（systemd 用户服务）

```bash
./scripts/run.sh                       # 第一次：建 .venv、装依赖、构建前端（看到启动信息后 Ctrl+C 停止）
./scripts/install-service.sh           # 装成 systemd 用户服务并立即启动（默认 8000 端口，--port 可改）
systemctl --user status mistake-tutor  # 查看状态；日志：journalctl --user -u mistake-tutor -f
./scripts/install-service.sh --remove  # 卸载
```

- 开机（未登录）自启需要开启 linger：`sudo loginctl enable-linger $USER`（脚本会检查并提示）
- 更新代码后（`git pull`）**必须重建前端**：systemd 服务的 `ExecStart` 直接跑 `research_agent.server`，不会像 `run.sh` 那样自动构建，不重建就会一直看到旧界面（比如前端修好的渲染问题看起来还在）：

  ```bash
  git pull
  ./scripts/run.sh --build-only        # 只在 frontend/dist 落后于 frontend/src 时执行 npm run build，构建完即退出
  systemctl --user restart mistake-tutor
  ```

  等价的强制写法：`cd frontend && npm run build`（需要 Node 20.19+ / 22.12+）。
- 浏览器 / 手机「添加到主屏幕」的 PWA 若仍显示旧界面：刷新一次即可（新 Service Worker 接管后页面会自动重载一次）；不行就彻底关掉 App 再打开。若怀疑缓存，浏览器 DevTools → Application → Service Workers → Unregister。
- 备份：`./scripts/backup.sh`（把 `data/` 和 `.env` 打包到 `backups/*.tar.gz`）
- 没有 systemd（容器 / WSL1）时：`nohup ./scripts/run.sh --skip-build >/tmp/mistake-tutor.log 2>&1 &`
- 公网入口配合 Cloudflare Tunnel / Tailscale / Caddy，见上面「公网访问」

### 方案 C：NAS / 服务器 Docker Compose

```bash
cp .env.example .env   # 填好 API Key
docker compose up -d --build
# 访问 http://<NAS IP>:8000
```

- `docker-compose.yml` 把 `./data` 挂载到容器 `/app/data`，镜像内已包含构建好的前端
- SQLite 要求**单容器单进程写**：不要开多副本，也不要把 `data/` 放到 SMB/NFS 共享上
- 镜像基于 `python:3.13-slim`（amd64/arm64 均有 wheel），不依赖 torch
- 公网部署（app + Cloudflare Tunnel）：`deploy/docker-compose.public.yml`

### 方案 D：手机 / 平板安装为 PWA

- **iPhone（Safari）**：打开站点 → 分享 → 「添加到主屏幕」
- **小米平板 / 安卓（Chrome / Edge）**：打开站点 → 菜单 → 「安装应用」/「添加到主屏幕」
- 阶段一：局域网 HTTP 即可用（快捷方式形式，功能完整）
- 想要完整 PWA（离线壳、独立窗口、Service Worker）：需要 HTTPS，用「公网访问」里的 Cloudflare Tunnel / Tailscale Funnel / Caddy 任一种即可（都自带 HTTPS）
- 公网暴露前请先执行 `scripts/enable-public.ps1` / `enable-public.sh` 开启登录保护（内置密码登录，见「公网访问」第 1 步）

## 数据模型（SQLite）

`students`、`knowledge_points`（含 `parent_id` 两级分类 + `aliases` 别名）、`mistakes`、`mistake_kps`、`explanations`、`tutor_messages`、`attempts`、`weakness_snapshots`、`quiz_papers`、`quiz_sections`、`quiz_items`、`quiz_attempts`、`llm_runs`

## API 一览（前缀 `/api`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health`、`/meta`、`/dashboard` | 健康检查、配置与字典、首页汇总 |
| GET | `/auth/status` | 登录状态（是否开启访问保护、当前会话是否已登录） |
| POST | `/auth/login`、`/auth/logout` | 密码登录（下发 `HttpOnly` 会话 cookie）/ 退出登录 |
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

接口文档：运行后访问 `/docs`（公网模式下需要先登录；`/api/health` 与 `/api/auth/*` 免登录）。

## 测试

```powershell
python -m pytest -q                      # 15 个测试：API 链路 + 公网登录保护（演示模式，临时数据目录）
python scripts\run.ps1                   # 启动后另开一个终端：
python scripts\smoke_test.py http://127.0.0.1:8000   # 真实进程 + 前端静态托管的端到端冒烟测试
# 公网模式（PUBLIC_ACCESS=true）冒烟测试要多传一个密码：
python scripts\smoke_test.py http://127.0.0.1:8000 <ACCESS_PASSWORD>
```

```bash
# Ubuntu 等价命令（首次先执行一次 ./scripts/run.sh，让它建好 .venv 并装依赖）
.venv/bin/python -m pip install -e ".[dev]"              # 装 pytest（只需一次）
.venv/bin/python -m pytest -q
./scripts/run.sh &                                       # 启动后端
.venv/bin/python scripts/smoke_test.py http://127.0.0.1:8000   # 端到端冒烟测试
```

## 里程碑进度

- **v0.1（当前）**：M0 骨架 + M1 入库分类 + M2 讲解追问 + M3 薄弱点 + M4 周卷（打印/在线）+ M5 基础部署（Windows / Ubuntu 脚本、Docker、PWA 清单与 Service Worker）+ 公网访问保护（密码登录，Cloudflare Tunnel / Tailscale Funnel / Caddy 三种接入方式）
- **v0.2 计划**：数学题 sympy 验算、周卷题目手动编辑 UI、知识点树自定义增删、图片裁剪/多图拼接、导出错题 PDF、薄弱点周报推送
- **v0.3 计划**：离线队列（PWA 后台同步）、家长端统计周报、按孩子年级自动筛选知识点、语音朗读讲解

## 注意事项

- 演示模式下所有 AI 输出均为占位内容，页面会显示「演示模式」提示，不会冒充真实结果
- 拍照识题结果**必须人工核对**（尤其是手写答案和公式）；正确答案缺失时，讲解会说明是模型推导
- 生成题（变式/新题）由模型产生，打印前建议快速过一遍答案；v0.2 起会对数学题做符号验算
- API Key 只放在 `.env`，不要提交；`data/` 含孩子学习数据，同理
- 公网访问务必先开登录保护（`PUBLIC_ACCESS=true` + `ACCESS_PASSWORD`），并且不要把 8000 端口直接映射到公网；`.env` 里的 `ACCESS_PASSWORD` 也属于敏感信息，和 API Key 一样别外传
- 界面与 A4 打印页都使用本地 KaTeX（`frontend/public/katex/`，不需要联网）：讲解 / 追问 / 解析里的 `\(...\)`、`\[...\]` 会在展示时由 `frontend/src/math.ts` 自动改写为 remark-math 认识的 `$...$`、`$$...$$`；错题列表和首页「最近录入」的题目摘要用 `components.tsx` 的 `InlineMath`（`math.ts` 的 `splitMath` + `katex.renderToString`）渲染行内公式，同样不会显示裸 `$`；A4 打印页由后端 `services/quizzes.py` 的 `PRINT_MATH_SCRIPT` 用同一套本地 KaTeX 渲染。升级 `katex` 依赖后请把 `frontend/node_modules/katex/dist` 下的 `katex.min.css`、`katex.min.js`、`contrib/auto-render.min.js`、`fonts/*.woff2` 重新拷到 `frontend/public/katex/`
