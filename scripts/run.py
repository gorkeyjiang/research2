#!/usr/bin/env python3
"""跨平台启动器（Windows / Ubuntu 通用，只依赖标准库）。

scripts/run.sh（Linux / Git Bash）和 scripts/run.ps1（Windows）都只是"找 Python"的薄包装，
真正的启动逻辑（.env、虚拟环境、前端构建、局域网地址、公网密码、启动后端）全部在这里，
保证两端行为完全一致。

用法：
    python scripts/run.py [--host 0.0.0.0] [--port 8000] [--skip-build] [--build-only] [--reload]
"""

from __future__ import annotations

import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parents[1]
IS_WINDOWS = os.name == "nt"
VENV_DIR = ROOT / ".venv"
MIN_PYTHON = (3, 11)
# 前端 Vite 8 要求 Node ^20.19.0 或 >=22.12.0
PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PASSWORD_LENGTH = 10

USAGE = """\
用法: run [--host 0.0.0.0] [--port 8000] [--skip-build] [--build-only] [--reload]

  --host, -h <地址>     监听地址（默认 0.0.0.0，同一局域网的平板/手机可访问）
  --port, -p <端口>     监听端口（默认 8000，也可用环境变量 PORT）
  --skip-build          跳过前端构建检查
  --build-only          只检查并构建前端（dist 落后于 src 时 npm run build），构建完就退出，不启动后端
  --reload              开发模式：后端代码改动后自动重启
  --help                显示本帮助
"""


def info(message: str = "") -> None:
    print(message, flush=True)


def fail(message: str) -> NoReturn:
    print(message, file=sys.stderr, flush=True)
    raise SystemExit(1)


def parse_args(argv: list[str]) -> dict:
    opts: dict = {
        "host": os.environ.get("HOST", "0.0.0.0"),
        "port": int(os.environ.get("PORT", "8000")),
        "skip_build": False,
        "build_only": False,
        "reload": False,
    }
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in {"--host", "-h"}:
            if index + 1 >= len(argv):
                fail("--host 需要一个地址参数\n\n" + USAGE)
            opts["host"] = argv[index + 1]
            index += 2
        elif arg in {"--port", "-p"}:
            if index + 1 >= len(argv):
                fail("--port 需要一个端口参数\n\n" + USAGE)
            try:
                opts["port"] = int(argv[index + 1])
            except ValueError:
                fail(f"端口不是数字：{argv[index + 1]}")
            index += 2
        elif arg == "--skip-build":
            opts["skip_build"] = True
            index += 1
        elif arg == "--build-only":
            opts["build_only"] = True
            index += 1
        elif arg == "--reload":
            opts["reload"] = True
            index += 1
        elif arg in {"--help", "-?"}:
            info(USAGE)
            raise SystemExit(0)
        else:
            fail(f"未知参数：{arg}\n\n{USAGE}")
    return opts


# --------------------------------------------------------------------------- #
# .env
# --------------------------------------------------------------------------- #
def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip().upper()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def upsert_env(path: Path, key: str, value: str) -> None:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#") or "=" not in stripped:
            continue
        if stripped.partition("=")[0].strip().upper() == key.upper():
            lines[index] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def ensure_env_file() -> None:
    env_path = ROOT / ".env"
    if env_path.is_file():
        return
    example = ROOT / ".env.example"
    if example.is_file():
        shutil.copyfile(example, env_path)
        info("已从 .env.example 创建 .env，请填写 OPENAI_API_KEY 等配置后重启。")


def public_access_enabled() -> bool:
    return read_env(ROOT / ".env").get("PUBLIC_ACCESS", "").lower() in {"1", "true", "yes", "on"}


def ensure_public_password() -> str | None:
    """公网模式下若未设置 ACCESS_PASSWORD，自动生成一个写回 .env。返回新生成的密码。"""
    env_path = ROOT / ".env"
    env = read_env(env_path)
    if env.get("PUBLIC_ACCESS", "").lower() not in {"1", "true", "yes", "on"}:
        return None
    if env.get("ACCESS_PASSWORD", ""):
        return None
    password = "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(PASSWORD_LENGTH))
    upsert_env(env_path, "ACCESS_PASSWORD", password)
    return password


# --------------------------------------------------------------------------- #
# 虚拟环境
# --------------------------------------------------------------------------- #
def venv_python() -> Path:
    return VENV_DIR / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")


def other_platform_venv_exists() -> bool:
    other = VENV_DIR / ("bin/python" if IS_WINDOWS else "Scripts/python.exe")
    return other.exists()


def run_cmd(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> bool:
    try:
        return subprocess.run(cmd, cwd=str(cwd or ROOT), env=env).returncode == 0
    except OSError as exc:
        print(f"执行失败：{' '.join(cmd)}（{exc}）", file=sys.stderr, flush=True)
        return False


def deps_ready(python: Path) -> bool:
    code = "import fastapi, uvicorn, sqlalchemy, pydantic_settings, openai, langgraph, PIL, httpx"
    try:
        proc = subprocess.run([str(python), "-c", code], cwd=str(ROOT), capture_output=True)
    except OSError:
        return False
    return proc.returncode == 0


def ensure_venv() -> Path:
    python = venv_python()

    if not python.exists() and VENV_DIR.exists():
        if other_platform_venv_exists():
            info("检测到 .venv 是另一个平台（Windows/Linux）创建的，正在重建 ...")
        shutil.rmtree(VENV_DIR, ignore_errors=True)

    if not python.exists():
        info("创建虚拟环境 .venv 并安装依赖 ...")
        if not run_cmd([sys.executable, "-m", "venv", str(VENV_DIR)]):
            fail(
                "创建虚拟环境失败。\n"
                "  - Ubuntu 需要 venv 模块：sudo apt install -y python3-venv（或 python3.12-venv）\n"
                "  - Windows 请确认安装 Python 时勾选了 pip / venv"
            )
        run_cmd([str(python), "-m", "pip", "install", "--upgrade", "pip", "--quiet"])

    if not deps_ready(python):
        info("安装项目依赖（pip install -e .） ...")
        if not run_cmd([str(python), "-m", "pip", "install", "-e", ".", "--quiet"]):
            fail(
                "依赖安装失败。\n"
                "  - 检查网络或 pip 源（可用 -i https://pypi.tuna.tsinghua.edu.cn/simple）\n"
                "  - Ubuntu 若缺少编译工具：sudo apt install -y python3-dev build-essential"
            )
    return python


# --------------------------------------------------------------------------- #
# 前端
# --------------------------------------------------------------------------- #
def newest_mtime(paths: list[Path]) -> float:
    newest = 0.0
    for path in paths:
        if path.is_file():
            try:
                newest = max(newest, path.stat().st_mtime)
            except OSError:
                continue
        elif path.is_dir():
            for child in path.rglob("*"):
                if child.is_file():
                    try:
                        newest = max(newest, child.stat().st_mtime)
                    except OSError:
                        continue
    return newest


def frontend_needs_build() -> bool:
    frontend = ROOT / "frontend"
    dist_index = frontend / "dist" / "index.html"
    if not dist_index.is_file():
        return True
    sources = [
        frontend / "src",
        frontend / "index.html",
        frontend / "package.json",
        frontend / "vite.config.ts",
    ]
    return newest_mtime(sources) > dist_index.stat().st_mtime


def find_npm() -> str | None:
    for name in (["npm.cmd", "npm"] if IS_WINDOWS else ["npm"]):
        found = shutil.which(name)
        if found:
            return found
    return None


def node_version_ok() -> tuple[bool, str]:
    """前端（Vite 8）要求 Node ^20.19.0 或 >=22.12.0。无法解析版本时不拦。"""
    node = shutil.which("node")
    if not node:
        return False, ""
    try:
        proc = subprocess.run([node, "-v"], capture_output=True, text=True)
    except OSError:
        return False, ""
    raw = (proc.stdout or "").strip().lstrip("vV")
    try:
        parts = [int(part) for part in raw.split(".")[:3]]
    except ValueError:
        return True, raw
    while len(parts) < 3:
        parts.append(0)
    major, minor = parts[0], parts[1]
    if major == 20:
        return minor >= 19, raw
    if major == 22:
        return minor >= 12, raw
    return major >= 23, raw


def build_frontend() -> None:
    frontend = ROOT / "frontend"
    npm = find_npm()
    if not npm:
        fail(
            "需要构建前端，但未找到 npm。\n"
            "  - Ubuntu：安装 Node 20.19+ 或 22.12+（推荐 nvm，或 NodeSource）：\n"
            "      curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash - && sudo apt install -y nodejs\n"
            "  - Windows：到 https://nodejs.org 安装 LTS 版本\n"
            "  - 也可以在有 Node 的机器上构建后把 frontend/dist 拷过来，再用 --skip-build 启动"
        )
    ok, raw = node_version_ok()
    if not ok:
        fail(
            f"需要构建前端，但 Node 版本不满足要求（当前：{raw or '未找到 node'}）。\n"
            "  前端（Vite 8）要求 Node ^20.19.0 或 >=22.12.0，请升级 Node 后重试。"
        )
    info("构建前端 ...")
    if not (frontend / "node_modules").is_dir():
        if not run_cmd([npm, "install", "--no-audit", "--no-fund"], cwd=frontend):
            fail("前端依赖安装失败（npm install），请检查网络或 npm 源。")
    if not run_cmd([npm, "run", "build"], cwd=frontend):
        fail("前端构建失败（npm run build）。")


# --------------------------------------------------------------------------- #
# 网络信息 / 提示
# --------------------------------------------------------------------------- #
def lan_ips() -> list[str]:
    """探测本机局域网 IPv4（不依赖 ip / ipconfig，Windows 与 Linux 行为一致）。"""
    ips: list[str] = []

    def add(ip: str) -> None:
        if not ip or ip in ips:
            return
        if ip.startswith("127.") or ip.startswith("169.254."):
            return
        ips.append(ip)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.2)
            sock.connect(("8.8.8.8", 80))  # UDP connect 不发包，只用来查出口网卡 IP
            add(sock.getsockname()[0])
    except OSError:
        pass

    try:
        for entry in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM):
            add(entry[4][0])
    except OSError:
        pass

    return ips


def is_loopback(host: str) -> bool:
    return host in {"127.0.0.1", "localhost", "::1"}


def firewall_hint(port: int) -> None:
    if IS_WINDOWS:
        rule = f"MistakeTutor TCP {port}"
        try:
            proc = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule", f"name={rule}"],
                capture_output=True,
            )
            found = proc.returncode == 0
        except OSError:
            found = True  # 探测失败就不打扰
        if not found:
            info("")
            info("  提示：如果平板/手机打不开页面，多半是 Windows 防火墙拦截。")
            info("        请用【管理员】终端运行一次：powershell -ExecutionPolicy Bypass -File scripts\\allow-lan.ps1")
    else:
        info("")
        info(f"  提示：局域网/公网访问 {port} 端口被拦时，放行防火墙（如已启用 ufw）：")
        info(f"        ./scripts/allow-lan.sh --port {port}     # 等价于 sudo ufw allow {port}/tcp")


def print_banner(host: str, port: int, new_password: str | None) -> None:
    info("")
    info("错题学习助手已启动：")
    info(f"  本机访问     http://localhost:{port}")
    if not is_loopback(host):
        ips = lan_ips()
        if ips:
            for ip in ips:
                info(f"  平板/手机    http://{ip}:{port}   （需连同一个 Wi-Fi / 局域网）")
        else:
            info(f"  平板/手机    http://<本机局域网IP>:{port}")
    info(f"  接口文档     http://localhost:{port}/docs")
    if new_password:
        info("")
        info("公网模式：已自动生成访问密码并写入 .env（ACCESS_PASSWORD）：")
        info(f"  {new_password}")
        info("  可用 scripts/enable-public.ps1 / scripts/enable-public.sh 更换密码。")
    elif public_access_enabled():
        info("  公网模式：访问需要密码登录（密码见 .env 的 ACCESS_PASSWORD）")
    if not is_loopback(host):
        firewall_hint(port)
    info("")


def launch(python: Path, host: str, port: int, reload: bool) -> None:
    env = os.environ.copy()
    src = str(ROOT / "src")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src + (os.pathsep + existing if existing else "")

    cmd = [str(python), "-m", "research_agent.server", "--host", host, "--port", str(port)]
    if reload:
        cmd.append("--reload")

    os.chdir(ROOT)
    if IS_WINDOWS:
        try:
            code = subprocess.call(cmd, cwd=str(ROOT), env=env)
        except KeyboardInterrupt:
            code = 0
        raise SystemExit(code)
    os.execve(cmd[0], cmd, env)  # POSIX：直接替换进程，Ctrl+C / 信号直达 uvicorn


def main() -> int:
    opts = parse_args(sys.argv[1:])

    if sys.version_info < MIN_PYTHON:
        fail(
            f"需要 Python 3.11 或更高版本（当前 {sys.version.split()[0]}）。\n"
            "  - Ubuntu 24.04：sudo apt update && sudo apt install -y python3 python3-venv\n"
            "  - Ubuntu 22.04（自带 3.10）：sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt update\n"
            "                             sudo apt install -y python3.12 python3.12-venv\n"
            "  - Windows：到 https://www.python.org 安装 3.11+"
        )

    os.chdir(ROOT)
    ensure_env_file()
    password = ensure_public_password()
    python = ensure_venv()

    if opts["build_only"]:
        # systemd / nohup 部署时用：git pull 之后跑一次，保证 frontend/dist 是新代码构建出来的
        if frontend_needs_build():
            build_frontend()
            info("前端构建完成，frontend/dist 已更新。")
        else:
            info("前端已是最新（frontend/dist 不比 frontend/src 旧），无需构建。")
        return 0

    if not opts["skip_build"] and frontend_needs_build():
        build_frontend()

    print_banner(opts["host"], opts["port"], password)
    launch(python, opts["host"], opts["port"], opts["reload"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


