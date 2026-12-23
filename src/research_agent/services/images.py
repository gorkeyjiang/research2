"""图片处理：任何上传图片（含 iPhone HEIC）统一转成压缩后的 JPEG 再保存/送模型。"""

from __future__ import annotations

import io
import uuid

from PIL import Image, ImageOps

from ..settings import get_settings

try:  # HEIC/HEIF 支持（iPhone 拍照常见）
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover - 取决于运行环境
    pillow_heif = None  # type: ignore[assignment]

MAX_SIDE = 1600


def normalize_image(data: bytes, filename: str = "") -> bytes:
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)
        return out.getvalue()
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"无法解析图片 {filename or '(未命名)'}：{exc}") from exc


def save_image_bytes(data: bytes, filename: str = "") -> str:
    """保存并返回相对数据目录的路径，例如 uploads/xxxx.jpg。"""
    uploads = get_settings().uploads_path
    uploads.mkdir(parents=True, exist_ok=True)
    jpeg = normalize_image(data, filename)
    name = f"{uuid.uuid4().hex}.jpg"
    (uploads / name).write_bytes(jpeg)
    return f"uploads/{name}"


def save_upload_file(filename: str, data: bytes) -> str:
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ValueError(f"图片过大（上限 {settings.max_upload_mb}MB）")
    return save_image_bytes(data, filename)
