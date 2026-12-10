"""テンプレートHTML → カルーセル画像（1080x1350 JPEG）。"""
from __future__ import annotations

import base64
import datetime as dt
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEEK = "月火水木金土日"


def _label(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.month}/{d.day}({WEEK[d.weekday()]})"


def _close(q):
    v = q["close"]
    if q["unit"] == "%":
        return f"{v:.2f}%"
    if q["unit"] == "円":
        return f"{v:.2f}円"
    s = f"{v:,.{q['digits']}f}"
    return f"${s}" if q["unit"] == "$" else s


def _pct(q):
    return f"{q['pct']:+.2f}%"


def _delta(q):
    """金利はbp、ドル円は円、それ以外は％で変化を出す。"""
    if q["unit"] == "%":
        return f"{q['change'] * 100:+.1f}bp"
    if q["unit"] == "円":
        return f"{q['change']:+.2f}円"
    return _pct(q)


def _cls(q):
    return "up" if q["pct"] > 0.005 else "down" if q["pct"] < -0.005 else "flat"


def _barstyle(q, cap=3.0):
    w = min(abs(q["pct"]) / cap, 1) * 50
    return f"left:50%;width:{w:.1f}%" if q["pct"] >= 0 else f"left:{50 - w:.1f}%;width:{w:.1f}%"


SUN = '<g><circle cx="{x}" cy="{y}" r="{r}" fill="#F7B500"/>{rays}</g>'
CLOUD = ('<g fill="{c}"><circle cx="{x}" cy="{y}" r="34"/><circle cx="{x2}" cy="{y2}" r="44"/>'
         '<circle cx="{x3}" cy="{y}" r="32"/><rect x="{rx}" y="{y}" width="132" height="34" rx="17"/></g>')


def _sun(x, y, r):
    import math
    rays = "".join(
        f'<line x1="{x + math.cos(a) * (r + 12):.0f}" y1="{y + math.sin(a) * (r + 12):.0f}" '
        f'x2="{x + math.cos(a) * (r + 30):.0f}" y2="{y + math.sin(a) * (r + 30):.0f}" '
        f'stroke="#F7B500" stroke-width="10" stroke-linecap="round"/>'
        for a in [i * math.pi / 4 for i in range(8)]
    )
    return SUN.format(x=x, y=y, r=r, rays=rays)


def _cloud(x, y, c="#B8C2D3"):
    return CLOUD.format(c=c, x=x, y=y, x2=x + 46, y2=y - 26, x3=x + 98, rx=x - 34)


def _rain(x, y, n):
    return "".join(
        f'<line x1="{x + i * 40}" y1="{y}" x2="{x + i * 40 - 10}" y2="{y + 34}" stroke="#2E6BD9" stroke-width="10" stroke-linecap="round"/>'
        for i in range(n)
    )


def weather_svg(w: str) -> str:
    body = {
        "晴れ": _sun(110, 110, 52),
        "晴れ時々くもり": _sun(88, 86, 42) + _cloud(96, 146),
        "くもり": _cloud(60, 120),
        "くもり時々雨": _cloud(60, 100) + _rain(70, 160, 2),
        "雨": _cloud(60, 96, "#7D889C") + _rain(50, 156, 4),
    }.get(w, _cloud(60, 120))
    return f'<svg width="220" height="220" viewBox="0 0 220 220">{body}</svg>'


def _character():
    for name, round_ in [("character.png", False), ("avatar.png", True), ("avatar.jpg", True)]:
        p = ROOT / "assets" / name
        if p.exists():
            mime = "image/png" if p.suffix == ".png" else "image/jpeg"
            return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode()}", round_
    return None, False


def build_html(market: dict, content: dict) -> str:
    env = Environment(loader=FileSystemLoader(ROOT / "src" / "templates"), autoescape=True)
    env.filters.update(close=_close, pct=_pct, delta=_delta, cls=_cls,
                       bgcls=lambda q: "bg" + _cls(q), barstyle=_barstyle,
                       movers=lambda qs, n=5: sorted(sorted(qs, key=lambda q: -abs(q["pct"]))[:n], key=lambda q: -q["pct"]))
    chara, round_ = _character()
    return env.get_template("slides.html").render(
        market=market, c=content, chara=chara, chara_round=round_,
        us_date_label=_label(market["us_date"]), jp_date_label=_label(market["jp_session"]),
        weather_svg=weather_svg(content["jp"]["weather"]),
    )


def render(market: dict, content: dict, outdir: Path) -> list[Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    html_path = outdir / "slides.html"
    html_path.write_text(build_html(market, content), encoding="utf-8")
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        page.goto(html_path.as_uri())
        page.wait_for_load_state("networkidle")
        slides = page.locator(".slide")
        for i in range(slides.count()):
            out = outdir / f"{i + 1}.jpg"
            slides.nth(i).screenshot(path=str(out), type="jpeg", quality=92)
            paths.append(out)
        browser.close()
    return paths


if __name__ == "__main__":
    import json, sys

    m, c = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
    print(render(m, c, Path(sys.argv[3])))
