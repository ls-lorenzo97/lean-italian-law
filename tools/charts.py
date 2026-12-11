"""The front page's pictures, as plain SVG: the banner and the charts.

Each chart is drawn twice, for GitHub's light and dark themes (the README picks one with <picture>),
and once per language. Nothing here reads the results: tools/readme.py passes the numbers in.

Colours: the two series are slots 1 and 2 of a categorical palette checked for colour-vision
deficiency on both surfaces (blue for state law, orange for regional law). Text is never drawn in a
series colour; every value that matters is printed beside its mark and repeated in a README table.
"""
from html import escape

FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

THEMES = {
    "light": {"surface": "#ffffff", "ink": "#1f2328", "ink2": "#59636e", "grid": "#e7e7e7", "base": "#c2c2c2",
              "series": ["#257de0", "#f47230"], "muted": "#d0d7de"},
    "dark": {"surface": "#0d1117", "ink": "#f0f6fc", "ink2": "#9198a1", "grid": "#262c36", "base": "#474f5a",
             "series": ["#338ced", "#e76624"], "muted": "#3d444d"},
}

GREEN, RED = "#009246", "#ce2b37"  # the flag


def _t(x, y, s, size, fill, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{extra}>{escape(s)}</text>')


def _bar_up(x, y_base, w, h, r=4):
    """A column growing up from the baseline: square at the baseline, rounded at the top."""
    if h <= 0:
        return ""
    r = min(r, w / 2, h)
    top = y_base - h
    return (f"M{x:.2f},{y_base:.2f} V{top + r:.2f} Q{x:.2f},{top:.2f} {x + r:.2f},{top:.2f} "
            f"H{x + w - r:.2f} Q{x + w:.2f},{top:.2f} {x + w:.2f},{top + r:.2f} V{y_base:.2f} Z")


def _bar_right(x, y, w, h, r=4):
    """A bar growing right from the baseline: square at the baseline, rounded at the end."""
    if w <= 0:
        return ""
    r = min(r, h / 2, w)
    return (f"M{x:.2f},{y:.2f} H{x + w - r:.2f} Q{x + w:.2f},{y:.2f} {x + w:.2f},{y + r:.2f} "
            f"V{y + h - r:.2f} Q{x + w:.2f},{y + h:.2f} {x + w - r:.2f},{y + h:.2f} H{x:.2f} Z")


def _nice_step(top, ticks=5):
    raw = top / ticks
    for e in range(0, 8):
        for m in (1, 2, 5):
            step = m * 10 ** e
            if step >= raw:
                return int(step)
    return int(raw)


def _compact(n, lang):
    if n >= 1000:
        k = n / 1000
        s = f"{k:.0f}" if k == int(k) else f"{k:.1f}"
        if lang == "it":
            s = s.replace(".", ",")
        return s + ("K" if lang == "en" else " mila")
    return str(n)


def years_chart(by_year, first, last, text, theme, lang, fmt, peak_note):
    """Stacked columns, one per year: references whose cited text was repealed that year.

    by_year: {year: (state, regional)}. text: title, subtitle, legend labels. peak_note: words after the
    peak's number (the year is printed on the axis).
    """
    T = THEMES[theme]
    W, H = 1200, 480
    left, right, top, bottom = 84, 28, 140, 48
    pw, ph = W - left - right, H - top - bottom
    years = list(range(first, last + 1))
    slot = pw / len(years)
    bw = min(24.0, slot * 0.7)
    peak = max(years, key=lambda y: sum(by_year.get(y, (0, 0))))
    vmax = sum(by_year.get(peak, (0, 0)))
    step = _nice_step(vmax, 6)
    ymax = step * -(-vmax // step)
    sy = ph / ymax
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-label="{escape(text["title"])}">',
           f'<title>{escape(text["title"])}</title><desc>{escape(text["subtitle"])}</desc>',
           f'<rect width="{W}" height="{H}" fill="{T["surface"]}"/>',
           _t(24, 40, text["title"], 26, T["ink"], 600),
           _t(24, 70, text["subtitle"], 17, T["ink2"])]
    lx = 24
    for i, lab in enumerate(text["legend"]):
        out.append(f'<rect x="{lx}" y="92" width="14" height="14" rx="3" fill="{T["series"][i]}"/>')
        out.append(_t(lx + 22, 105, lab, 16, T["ink2"]))
        lx += 22 + 9.2 * len(lab) + 32
    y0 = top + ph
    v = 0
    while v <= ymax:
        y = y0 - v * sy
        if v:
            out.append(f'<line x1="{left}" x2="{W - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{T["grid"]}" stroke-width="1"/>')
        out.append(_t(left - 12, y + 5, _compact(v, lang) if ymax >= 10000 else fmt(v), 15, T["ink2"], anchor="end",
                      extra=' style="font-variant-numeric: tabular-nums"'))
        v += step
    for i, y in enumerate(years):
        s, r = by_year.get(y, (0, 0))
        x = left + i * slot + (slot - bw) / 2
        hs, hr = s * sy, r * sy
        if s:
            out.append(f'<path d="{_bar_up(x, y0, bw, hs, r=0 if r else 4)}" fill="{T["series"][0]}"/>')
        if r:
            gap = 2 if s else 0
            out.append(f'<path d="{_bar_up(x, y0 - hs - gap, bw, max(hr - gap, 1.5))}" fill="{T["series"][1]}"/>')
        if y % 10 == 0 or y == last:
            out.append(_t(x + bw / 2, y0 + 28, str(y), 15, T["ink2"], anchor="middle"))
    out.append(f'<line x1="{left}" x2="{W - right}" y1="{y0}" y2="{y0}" stroke="{T["base"]}" stroke-width="1"/>')
    i = years.index(peak)
    px = left + i * slot + slot / 2
    py = y0 - vmax * sy
    out.append(_t(px + bw / 2 + 10, py + 16, f"{fmt(vmax)} {peak_note}", 17, T["ink"], 600))
    out.append("</svg>")
    return "\n".join(out)


def region_chart(rows, text, theme, lang, fmt):
    """Horizontal bars, one per Region: faults in its laws in force. rows: [(name, value or None, note)]."""
    T = THEMES[theme]
    W = 1200
    row_h, bar_h = 34, 18
    left, top = 270, 108
    H = top + row_h * len(rows) + 24
    vmax = max(v for _, v, _ in rows if v is not None)
    pw = W - left - 120
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-label="{escape(text["title"])}">',
           f'<title>{escape(text["title"])}</title><desc>{escape(text["subtitle"])}</desc>',
           f'<rect width="{W}" height="{H}" fill="{T["surface"]}"/>',
           _t(24, 40, text["title"], 26, T["ink"], 600),
           _t(24, 70, text["subtitle"], 17, T["ink2"])]
    for i, (name, v, note) in enumerate(rows):
        y = top + i * row_h
        out.append(_t(left - 16, y + bar_h - 2, name, 17, T["ink"], anchor="end"))
        if v is None:
            out.append(_t(left + 2, y + bar_h - 2, note, 16, T["ink2"], extra=' font-style="italic"'))
            continue
        w = max(2.0, v / vmax * pw)
        out.append(f'<path d="{_bar_right(left, y, w, bar_h)}" fill="{T["series"][1]}"/>')
        out.append(_t(left + w + 8, y + bar_h - 2, fmt(v), 16, T["ink"], 600,
                      extra=' style="font-variant-numeric: tabular-nums"'))
    out.append(f'<line x1="{left}" x2="{left}" y1="{top - 6}" y2="{top + row_h * len(rows) - 10}" stroke="{T["base"]}" stroke-width="1"/>')
    out.append("</svg>")
    return "\n".join(out)


def banner(title, subtitle, tagline, stats):
    """The 1280 x 640 banner: the flag's green and red at the sides, a proof turnstile, the title.

    stats: three (number, label) pairs printed in a row under the title.
    """
    W, H = 1280, 640
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           f'aria-label="{escape(title)}, {escape(subtitle)}">',
           f"<title>{escape(title)} · {escape(subtitle)}</title>",
           f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
           f'<rect width="128" height="{H}" fill="{GREEN}"/>',
           f'<rect x="{W - 128}" width="128" height="{H}" fill="{RED}"/>']
    # the mark: "⊢", the turnstile of a proof, inside a rounded square
    cx, cy = W / 2, 150
    out.append(f'<rect x="{cx - 56}" y="{cy - 56}" width="112" height="112" rx="22" fill="none" stroke="#1f2328" stroke-width="8"/>')
    out.append(f'<rect x="{cx - 26}" y="{cy - 32}" width="10" height="64" rx="3" fill="#1f2328"/>')
    out.append(f'<rect x="{cx - 26}" y="{cy - 5}" width="54" height="10" rx="3" fill="#1f2328"/>')
    out.append(_t(cx, 300, title, 72, "#1f2328", 700, "middle"))
    out.append(_t(cx, 352, subtitle, 34, "#00703c", 500, "middle"))
    out.append(_t(cx, 400, tagline, 24, "#59636e", 400, "middle"))
    xs = [cx - 330, cx, cx + 330]
    for x, (num, lab) in zip(xs, stats):
        out.append(_t(x, 500, num, 46, "#1f2328", 700, "middle"))
        out.append(_t(x, 534, lab, 20, "#59636e", 400, "middle"))
    out.append(f'<line x1="{cx - 165}" x2="{cx - 165}" y1="462" y2="540" stroke="#d0d7de" stroke-width="2"/>')
    out.append(f'<line x1="{cx + 165}" x2="{cx + 165}" y1="462" y2="540" stroke="#d0d7de" stroke-width="2"/>')
    out.append("</svg>")
    return "\n".join(out)
