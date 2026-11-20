#!/usr/bin/env python3
"""Иконка приложения в двух вариантах: светлая (днём) и тёмная (в тёмном режиме macOS).

Собирает:
  build/AppIcon.icon  — пакет Icon Composer: фон и рисунок со специализацией appearance=dark;
                        его компилирует actool в Assets.car (иконка сама меняется с темой);
  build/AppIcon.icns  — запасная светлая иконка для старых систем.
"""
import json, math, random, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

out_dir = Path(sys.argv[1]); out_dir.mkdir(parents=True, exist_ok=True)
S = 1024
THEMES = {
    "light": {"bg": (250, 250, 249), "line": (176, 176, 176), "node": (110, 110, 110), "hubs": (90, 90, 90), "acc": (138, 92, 246)},
    "dark":  {"bg": (30, 30, 30),    "line": (88, 88, 88),    "node": (168, 168, 168), "hubs": (196, 196, 196), "acc": (167, 139, 250)},
}


def art(th, pad=0, with_bg=False, radius=0):
    """Рисунок графа на прозрачном холсте (или с фоном для .icns)."""
    random.seed(7)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if with_bg:
        d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=radius, fill=th["bg"] + (255,))
    k = (S - 2 * pad) / S                      # рисунок ужимается внутрь подложки
    c0 = S / 2
    P = lambda x, y: (c0 + (x - c0) * k, c0 + (y - c0) * k)
    cx, cy = S / 2, S / 2 + 10
    hub = P(cx - 40, cy - 30)
    pts = []
    for _ in range(46):
        a = random.random() * 2 * math.pi
        r = 70 + math.sqrt(random.random()) * 300
        pts.append(P(cx + math.cos(a) * r, cy + math.sin(a) * r * 0.92))
    clusters = [P(cx + 195, cy + 165), P(cx - 225, cy + 150), P(cx + 165, cy - 210)]
    for c in clusters:
        for i in range(14):
            a = i / 14 * 2 * math.pi
            pts.append((c[0] + math.cos(a) * 68 * k, c[1] + math.sin(a) * 68 * k))
    w = lambda v: max(1, int(round(v * k)))
    for p in pts[:46]:
        if random.random() < 0.55:
            d.line([hub, p], fill=th["line"] + (255,), width=w(6))
    for i, c in enumerate(clusters):
        for p in pts[46 + i * 14: 60 + i * 14]:
            d.line([c, p], fill=th["line"] + (255,), width=w(5))
        d.line([hub, c], fill=th["acc"] + (255,), width=w(10))
    R = lambda p, r: [p[0] - r * k, p[1] - r * k, p[0] + r * k, p[1] + r * k]
    for p in pts:
        d.ellipse(R(p, 14), fill=th["node"] + (255,))
    for c in clusters:
        d.ellipse(R(c, 29), fill=th["hubs"] + (255,))
    d.ellipse(R(hub, 50), fill=th["acc"] + (255,))
    return img


# ---------- пакет .icon (Icon Composer) ----------
icon = out_dir / "AppIcon.icon"
shutil.rmtree(icon, ignore_errors=True)
(icon / "Assets").mkdir(parents=True)
art(THEMES["light"]).save(icon / "Assets" / "daygraph.png")
art(THEMES["dark"]).save(icon / "Assets" / "nightgraph.png")
col = lambda rgb: "extended-srgb:" + ",".join(f"{v / 255:.5f}" for v in rgb) + ",1.00000"
spec = {
    "fill": {"solid": col(THEMES["light"]["bg"])},
    "fill-specializations": [
        {"value": {"solid": col(THEMES["light"]["bg"])}},
        {"appearance": "dark", "value": {"solid": col(THEMES["dark"]["bg"])}},
    ],
    "groups": [{
        # два слоя: дневной прячется в тёмном режиме, ночной — в светлом
        "layers": [
            {"name": "night", "image-name": "nightgraph.png", "glass": False,
             "hidden-specializations": [{"appearance": "light", "value": True}, {"appearance": "dark", "value": False}]},
            {"name": "day", "image-name": "daygraph.png", "glass": False,
             "hidden-specializations": [{"appearance": "light", "value": False}, {"appearance": "dark", "value": True}]},
        ],
        "shadow": {"kind": "none", "opacity": 0},
        "translucency": {"enabled": False, "value": 0},
        "lighting": "individual",
        "specular": False,
    }],
    "supported-platforms": {"squares": ["macOS"]},
}
(icon / "icon.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")

# ---------- запасной .icns (светлый) ----------
iconset = out_dir / "AppIcon.iconset"
shutil.rmtree(iconset, ignore_errors=True); iconset.mkdir()
flat = art(THEMES["light"], pad=100, with_bg=True, radius=185)
for size in [16, 32, 64, 128, 256, 512, 1024]:
    im = flat.resize((size, size), Image.LANCZOS)
    if size <= 512:
        im.save(iconset / f"icon_{size}x{size}.png")
    if size >= 32:
        im.save(iconset / f"icon_{size // 2}x{size // 2}@2x.png")
subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out_dir / "AppIcon.icns")], check=True)
print("icon ok")
