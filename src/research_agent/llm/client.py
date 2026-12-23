from __future__ import annotations

import base64
import json
import re
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

from ..settings import get_settings


class LLMError(RuntimeError):
    pass


def active_provider() -> str:
    return get_settings().llm_provider_resolved


def resolve_model(kind: str = "main", *, has_images: bool = False) -> str:
    s = get_settings()
    if has_images:
        return s.model_vision or s.model_main
    if kind == "fast":
        return s.model_fast or s.model_main
    return s.model_main


def _client():
    from openai import AsyncOpenAI

    s = get_settings()
    if not s.openai_api_key:
        raise LLMError("未配置 OPENAI_API_KEY，请在 .env 中填写，或设置 LLM_PROVIDER=fake 使用演示模式")
    return AsyncOpenAI(
        api_key=s.openai_api_key,
        base_url=s.openai_base_url or None,
        timeout=s.llm_timeout_sec,
        max_retries=1,
    )


def _absolute_image(path: str) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    return get_settings().data_path / p


def image_data_url(path: str) -> str:
    p = _absolute_image(path)
    if not p.exists():
        return ""
    suffix = p.suffix.lower()
    mime = {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(suffix, "image/jpeg")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def build_user_content(text: str, images: list[str] | None = None) -> Any:
    if not images:
        return text
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    for img in images:
        url = image_data_url(img)
        if url:
            content.append({"type": "image_url", "image_url": {"url": url}})
    return content


def log_run(
    purpose: str,
    model: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int = 0,
    status: str = "ok",
) -> None:
    try:
        from ..db.base import session_scope
        from ..db.models import LLMRun

        with session_scope() as session:
            session.add(
                LLMRun(
                    purpose=purpose,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=latency_ms,
                    status=status,
                )
            )
    except Exception:
        pass


def parse_json_loose(text: str) -> dict:
    """兼容模型偶尔输出 ```json 代码块或前后带说明的情况。"""
    text = (text or "").strip()
    if not text:
        raise LLMError("模型返回为空")
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise LLMError(f"模型返回的不是合法 JSON：{text[:200]}")
        data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise LLMError("模型返回的 JSON 顶层必须是对象")
    return data



async def chat_json(
    purpose: str,
    system: str,
    user: str,
    *,
    images: list[str] | None = None,
    model_kind: str = "main",
    temperature: float = 0.2,
    fake_fn: Callable[[], dict] | None = None,
) -> tuple[dict, str]:
    """调用模型并解析 JSON。返回 (数据, 使用的模型名)。"""
    if active_provider() == "fake":
        data = fake_fn() if fake_fn else {}
        return data, "fake"

    model = resolve_model(model_kind, has_images=bool(images))
    client = _client()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": build_user_content(user, images)},
    ]
    start = time.perf_counter()
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            try:
                resp = await client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    response_format={"type": "json_object"},
                )
            except Exception:
                # 部分兼容端点不支持 response_format，退回普通调用
                resp = await client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                )
            content = resp.choices[0].message.content or ""
            data = parse_json_loose(content)
            usage = getattr(resp, "usage", None)
            log_run(
                purpose,
                model,
                getattr(usage, "prompt_tokens", 0) or 0,
                getattr(usage, "completion_tokens", 0) or 0,
                int((time.perf_counter() - start) * 1000),
                "ok",
            )
            return data, model
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt == 0:
                messages.append({"role": "assistant", "content": "（上一次返回无法解析）"})
                messages.append({"role": "user", "content": "请只返回一个合法的 JSON 对象，不要附加任何解释或代码块标记。"})
    log_run(purpose, model, 0, 0, int((time.perf_counter() - start) * 1000), "error")
    raise LLMError(f"调用模型失败（{purpose}）：{last_error}")


async def chat_text(
    purpose: str,
    system: str,
    user: str,
    *,
    images: list[str] | None = None,
    model_kind: str = "main",
    temperature: float = 0.3,
    fake_text: str = "",
) -> tuple[str, str]:
    if active_provider() == "fake":
        return fake_text, "fake"
    model = resolve_model(model_kind, has_images=bool(images))
    client = _client()
    start = time.perf_counter()
    resp = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": build_user_content(user, images)},
        ],  # type: ignore[arg-type]
        temperature=temperature,
    )
    content = resp.choices[0].message.content or ""
    usage = getattr(resp, "usage", None)
    log_run(
        purpose,
        model,
        getattr(usage, "prompt_tokens", 0) or 0,
        getattr(usage, "completion_tokens", 0) or 0,
        int((time.perf_counter() - start) * 1000),
        "ok",
    )
    return content, model


async def stream_text(
    purpose: str,
    system: str,
    user: str,
    *,
    history: list[dict[str, str]] | None = None,
    images: list[str] | None = None,
    model_kind: str = "main",
    temperature: float = 0.4,
    fake_text: str = "",
) -> AsyncIterator[str]:
    """流式输出文本增量。"""
    if active_provider() == "fake":
        chunk_size = 24
        for i in range(0, len(fake_text), chunk_size):
            yield fake_text[i : i + chunk_size]
        return

    model = resolve_model(model_kind, has_images=bool(images))
    client = _client()
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for msg in history or []:
        messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})
    messages.append({"role": "user", "content": build_user_content(user, images)})
    start = time.perf_counter()
    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            stream=True,
        )
        async for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            text = getattr(delta, "content", None) if delta else None
            if text:
                yield text
        log_run(purpose, model, 0, 0, int((time.perf_counter() - start) * 1000), "ok")
    except Exception as exc:  # noqa: BLE001
        log_run(purpose, model, 0, 0, int((time.perf_counter() - start) * 1000), "error")
        raise LLMError(f"调用模型失败（{purpose}）：{exc}") from exc
