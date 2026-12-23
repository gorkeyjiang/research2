"""生成 PWA 图标（错题助手）：运行 python scripts/make_icons.py。"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend" / "public"


def find_font(size: int):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def make_icon(size: int, path: Path) -> None:
    img = Image.new("RGB", (size, size), "#2563eb")
    draw = ImageDraw.Draw(img)
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(37 + (29 - 37) * t)
        g = int(99 + (78 - 99) * t)
        b = int(235 + (216 - 235) * t)
        draw.line([(0, y), (size, y)], fill=(r, g, b))
    pad = int(size * 0.16)
    radius = int(size * 0.14)
    draw.rounded_rectangle([pad, pad, size - pad, size - pad], radius=radius, fill="#ffffff")
    font = find_font(int(size * 0.42))
    text = "错"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2 - bbox[0], (size - th) / 2 - bbox[1]), text, font=font, fill="#1d4ed8")
    img.save(path, format="PNG")


if __name__ == "__main__":
    PUBLIC.mkdir(parents=True, exist_ok=True)
    make_icon(192, PUBLIC / "pwa-192x192.png")
    make_icon(512, PUBLIC / "pwa-512x512.png")
    make_icon(180, PUBLIC / "apple-touch-icon.png")
    print("icons generated in", PUBLIC)
