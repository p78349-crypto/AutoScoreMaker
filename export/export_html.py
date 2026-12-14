"""Standalone offline HTML/SVG multi-instrument score + Web Audio player exporter."""
from __future__ import annotations

import html
import json
from pathlib import Path

from staffview.render import BOTTOM_E4, diatonic

_COLORS = {
    "vocals": "#4F9CF9", "piano": "#10B981", "guitar": "#F59E0B",
    "bass": "#A855F7", "drum": "#EF4444", "synth": "#38BDF8",
}


def _render_system_svg(
    tracks: list,
    t_start: float,
    t_end: float,
    sec_per_m: float,
    m_start: int,
    px_per_sec: float,
    svg_id: str,
) -> tuple[str, int, int, list[dict]]:
    pad_x = 58
    row_h = 92
    span = max(sec_per_m, t_end - t_start)
    total_w = max(720, int(span * px_per_sec) + pad_x + 30)
    total_h = max(140, len(tracks) * row_h + 34)
    parts: list[str] = []

    t_cur, m_idx = t_start, m_start
    while t_cur <= t_end + 1e-6:
        x = pad_x + (t_cur - t_start) * px_per_sec
        parts.append(
            f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{total_h}" '
            f'stroke="#334155" stroke-dasharray="4 4" stroke-width="1"/>'
            f'<text x="{x + 4:.1f}" y="14" fill="#94a3b8" font-size="11">{m_idx}</text>'
        )
        m_idx += 1
        t_cur += sec_per_m

    events: list[dict] = []
    for idx, t in enumerate(tracks):
        y0 = 24 + idx * row_h
        tim = getattr(t, "_timbre", "drum" if t.kind == "drum" else "piano")
        col = _COLORS.get(tim, "#4F9CF9")
        tname = html.escape(str(t.name))
        parts.append(
            f'<rect x="4" y="{y0}" width="{total_w - 8}" height="{row_h - 8}" '
            f'rx="8" fill="#1e242e" stroke="#334155"/>'
            f'<text x="14" y="{y0 + 16}" fill="#e2e8f0" font-size="12" font-weight="bold">{tname}</text>'
        )
        gap = 7
        staff_top = y0 + 28
        for li in range(5):
            ly = staff_top + li * gap
            parts.append(f'<line x1="12" y1="{ly}" x2="{total_w - 12}" y2="{ly}" stroke="#64748b" stroke-width="1"/>')
        clef = "𝄢" if tim == "bass" else ("♫" if tim == "drum" else "𝄞")
        parts.append(f'<text x="20" y="{staff_top + 3.2 * gap}" fill="#e2e8f0" font-size="24">{clef}</text>')
        base_d = (2 * 7 + 4) if tim == "bass" else BOTTOM_E4
        bottom_y = staff_top + 4 * gap
        for n in t.notes:
            if n.start < t_start - 1e-6 or n.start >= t_end - 1e-6:
                continue
            nx = pad_x + (n.start - t_start) * px_per_sec
            d, sharp = diatonic(n.midi)
            ny = max(y0 + 14, min(y0 + row_h - 14, bottom_y - (d - base_d) * (gap / 2)))
            parts.append(
                f'<ellipse cx="{nx:.1f}" cy="{ny:.1f}" rx="4.2" ry="3.2" fill="{col}"/>'
                f'<line x1="{nx + 4:.1f}" y1="{ny:.1f}" x2="{nx + 4:.1f}" y2="{ny - 16:.1f}" stroke="{col}" stroke-width="1.5"/>'
            )
            if sharp:
                parts.append(f'<text x="{nx - 9:.1f}" y="{ny + 3:.1f}" fill="{col}" font-size="9">#</text>')
            if getattr(n, "lyric", ""):
                lyr = html.escape(str(n.lyric))
                parts.append(f'<text x="{nx - 4:.1f}" y="{y0 + row_h - 12}" fill="#cbd5e1" font-size="9">{lyr}</text>')
            events.append({"s": round(n.start - t_start, 3), "e": round(n.end - t_start, 3), "m": int(n.midi), "t": tim})

    parts.append(f'<line id="{svg_id}_ph" x1="{pad_x}" y1="0" x2="{pad_x}" y2="{total_h}" stroke="#ef4444" stroke-width="2"/>')
    svg = f'<svg width="{total_w}" height="{total_h}" viewBox="0 0 {total_w} {total_h}">{"".join(parts)}</svg>'
    return svg, total_w, total_h, events


def _build_html_doc(
    title: str,
    bpm: float,
    meter: str,
    sections_html: str,
    events: list[dict],
    max_t: float,
    nav_html: str = "",
) -> str:
    safe_title = html.escape(title)
    events_json = json.dumps(events)
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{safe_title}</title>
<style>
body{{margin:0;padding:18px;font-family:"Malgun Gothic",system-ui,sans-serif;background:#181a1f;color:#e2e6ed}}
.bar{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px}}
a.nav,button{{padding:8px 14px;border-radius:8px;border:1px solid #2d323b;background:#2b3038;color:#e2e6ed;cursor:pointer;font-weight:bold;text-decoration:none}}
button.primary{{background:#4f9cf9;border-color:#4f9cf9;color:#fff}}
.wrap{{overflow-x:auto;border:1px solid #2d323b;border-radius:10px;background:#14171c;padding:8px;margin-bottom:14px;page-break-inside:avoid}}
.pg{{font-size:12px;color:#94a3b8;margin:4px 0 6px}}
@media print{{body{{background:#fff;color:#000}}.bar{{display:none}}.wrap{{border:none;overflow:visible}}}}
</style>
</head>
<body>
<div class="bar">
  <strong>{safe_title}</strong>
  <span>BPM {bpm:.0f} · {html.escape(meter)}</span>
  <button class="primary" onclick="playScore()">▶ Play</button>
  <button onclick="stopScore()">■ Stop</button>
  <button onclick="window.print()">🖨 Print / PDF</button>
  {nav_html}
</div>
{sections_html}
<script>
const EV={events_json};
const MAX_T={max_t:.3f};
let ctx=null, timer=null, t0=0;
function stopScore(){{
  if(timer){{clearInterval(timer);timer=null;}}
  if(ctx){{ctx.close();ctx=null;}}
}}
function playScore(){{
  stopScore();
  ctx=new (window.AudioContext||window.webkitAudioContext)();
  const now=ctx.currentTime+0.05; t0=performance.now();
  EV.forEach(ev=>{{
    const dur=Math.max(0.06,ev.e-ev.s);
    const osc=ctx.createOscillator(), g=ctx.createGain();
    osc.type=ev.t==='bass'?'triangle':(ev.t==='synth'?'sawtooth':'sine');
    osc.frequency.value=440*Math.pow(2,(ev.m-69)/12);
    g.gain.setValueAtTime(0.001,now+ev.s);
    g.gain.exponentialRampToValueAtTime(0.12,now+ev.s+0.015);
    g.gain.exponentialRampToValueAtTime(0.001,now+ev.s+dur);
    osc.connect(g); g.connect(ctx.destination);
    osc.start(now+ev.s); osc.stop(now+ev.s+dur+0.02);
  }});
  timer=setInterval(()=>{{if((performance.now()-t0)/1000>=MAX_T)stopScore();}},100);
}}
</script>
</body>
</html>"""


def export_score_html(
    tracks: list,
    out_path: str,
    *,
    bpm: float = 120.0,
    meter: str = "4/4",
    title: str = "AutoScoreMaker Score",
    measures_per_page: int = 8,
    split_files: bool = False,
) -> list[str]:
    max_t = max((n.end for t in tracks for n in t.notes), default=8.0)
    beats_num = int(meter.split("/")[0]) if "/" in meter else 4
    sec_per_m = (60.0 / max(40.0, bpm)) * beats_num
    page_dur = max(sec_per_m, sec_per_m * max(1, measures_per_page))
    px_per_sec = 72.0

    ranges: list[tuple[float, float, int]] = []
    t_cur, m_cur = 0.0, 1
    while t_cur < max_t or not ranges:
        ranges.append((t_cur, min(max_t + 0.5, t_cur + page_dur), m_cur))
        t_cur += page_dur
        m_cur += max(1, measures_per_page)

    out = Path(out_path)
    if split_files and len(ranges) > 1:
        written: list[str] = []
        total_p = len(ranges)
        for idx, (ts, te, ms) in enumerate(ranges, 1):
            svg, _, _, evs = _render_system_svg(tracks, ts, te, sec_per_m, ms, px_per_sec, f"p{idx}")
            part_path = out.with_name(f"{out.stem}_p{idx:02d}{out.suffix}")
            prev_link = f'<a class="nav" href="{out.stem}_p{idx-1:02d}{out.suffix}">◀ Prev</a>' if idx > 1 else ""
            next_link = f'<a class="nav" href="{out.stem}_p{idx+1:02d}{out.suffix}">Next ▶</a>' if idx < total_p else ""
            nav = f'<span>Page {idx}/{total_p}</span> {prev_link} {next_link}'
            sec_html = f'<div class="wrap"><div class="pg">Measures {ms}~{ms + measures_per_page - 1}</div>{svg}</div>'
            part_path.write_text(_build_html_doc(f"{title} ({idx}/{total_p})", bpm, meter, sec_html, evs, te - ts, nav), encoding="utf-8")
            written.append(str(part_path))
        return written

    sections: list[str] = []
    all_events: list[dict] = []
    for idx, (ts, te, ms) in enumerate(ranges, 1):
        svg, _, _, evs = _render_system_svg(tracks, ts, te, sec_per_m, ms, px_per_sec, f"s{idx}")
        for ev in evs:
            all_events.append({"s": round(ev["s"] + ts, 3), "e": round(ev["e"] + ts, 3), "m": ev["m"], "t": ev["t"]})
        sections.append(f'<div class="wrap"><div class="pg">Measures {ms}~{ms + measures_per_page - 1}</div>{svg}</div>')
    out.write_text(_build_html_doc(title, bpm, meter, "\n".join(sections), all_events, max_t), encoding="utf-8")
    return [str(out)]
