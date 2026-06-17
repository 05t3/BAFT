"""
BAFT - HTML Report Generator
Dark forensic theme: deep navy/slate base, cyan accent, amber for warnings, red for critical.
"""

import json
import html
from pathlib import Path
from datetime import datetime


SEVERITY_COLOR = {
    "high":   "#ef4444",
    "medium": "#f59e0b",
    "low":    "#22d3ee",
}

# Inline SVG icons - no external deps, render perfectly in dark reports
BROWSER_SVG = {
    "firefox": """<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">
<circle cx="12" cy="12" r="10" fill="#FF6611"/>
<path d="M12 2C8.5 2 5.5 3.8 3.8 6.5c.8-.5 1.8-.8 2.8-.8 1.5 0 2.8.6 3.8 1.6-.5.1-1 .3-1.4.6 1.2.1 2.2.7 3 1.5.2-.6.3-1.3.3-2C12.3 5 10.5 3.3 8.2 3c1.2-.7 2.5-1 3.8-1z" fill="#FF9500"/>
<path d="M12 22c5.5 0 10-4.5 10-10 0-1.8-.5-3.5-1.3-5-1 1.5-2.7 2.5-4.7 2.5-3 0-5.5-2.5-5.5-5.5 0-.8.2-1.5.5-2.2C9.5 2.3 8 2 6.5 2.5 4 3.5 2 5.5 2 8c0 2.3 1 4.3 2.5 5.8.5.4 1 .7 1.5.9C6 16 6 17.5 6.5 19c.8 1.8 2.8 3 5.5 3z" fill="#FF4B00"/>
<circle cx="12" cy="12" r="4" fill="#1A2E50"/>
<circle cx="12" cy="12" r="2.5" fill="#2B3EFF" opacity="0.7"/>
</svg>""",

    "chrome": """<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">
<circle cx="12" cy="12" r="10" fill="#fff"/>
<path d="M12 2a10 10 0 0 1 8.66 5H12a5 5 0 0 0-5 5 5 5 0 0 0 .18 1.32L3.34 8A10 10 0 0 1 12 2z" fill="#EA4335"/>
<path d="M22 12a10 10 0 0 1-5 8.66l-3.46-6A5 5 0 0 0 17 12z" fill="#34A853"/>
<path d="M7 12a5 5 0 0 0 5 5 5 5 0 0 0 1.54-.25L9.34 22.66A10 10 0 0 1 2 12z" fill="#FBBC05"/>
<circle cx="12" cy="12" r="4" fill="#4285F4"/>
<circle cx="12" cy="12" r="2" fill="#fff"/>
</svg>""",

    "brave": """<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">
<path d="M12 2L3 6v6c0 5.1 3.8 9.9 9 11 5.2-1.1 9-5.9 9-11V6L12 2z" fill="#FB542B"/>
<path d="M12 4.5L5 8v4c0 3.9 2.9 7.5 7 8.5 4.1-1 7-4.6 7-8.5V8L12 4.5z" fill="#FF7654"/>
<path d="M15.5 10.5l-1-2.5H9.5L8.5 10.5 12 15l3.5-4.5z" fill="#fff"/>
<path d="M12 13.5l2.5-3H9.5l2.5 3z" fill="#FB542B" opacity="0.6"/>
</svg>""",

    "edge": """<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">
<defs>
  <linearGradient id="eg1" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" style="stop-color:#0078D4"/>
    <stop offset="100%" style="stop-color:#50E6FF"/>
  </linearGradient>
  <linearGradient id="eg2" x1="0%" y1="0%" x2="100%" y2="100%">
    <stop offset="0%" style="stop-color:#1B4F72"/>
    <stop offset="100%" style="stop-color:#2980B9"/>
  </linearGradient>
</defs>
<path d="M21 13.5C21 9.36 18.32 5.87 14.5 4.5c1.5 1.5 2.5 3.5 2.5 5.5 0 4.4-3.6 8-8 8-1.6 0-3.1-.5-4.4-1.3.9 3 3.7 5.1 7 5.3 4.7.3 9.4-3.5 9.4-8.5z" fill="url(#eg1)"/>
<path d="M3 12C3 7.03 7.03 3 12 3c1.2 0 2.4.2 3.5.6C13.9 2.2 12 1.8 10 2 5.58 2 2 5.58 2 10c0 3.5 2.1 6.5 5.1 7.9C5 16.5 3 14.4 3 12z" fill="url(#eg2)"/>
<circle cx="12" cy="12" r="3.5" fill="#fff" opacity="0.9"/>
<circle cx="12" cy="12" r="2" fill="#0078D4"/>
</svg>""",
}

# Fallback text icon for unknown browsers
BROWSER_SVG_DEFAULT = """<svg viewBox="0 0 24 24" width="22" height="22" xmlns="http://www.w3.org/2000/svg">
<circle cx="12" cy="12" r="10" fill="#334155"/>
<circle cx="12" cy="12" r="6" fill="none" stroke="#94a3b8" stroke-width="1.5"/>
<line x1="12" y1="2" x2="12" y2="22" stroke="#94a3b8" stroke-width="1"/>
<ellipse cx="12" cy="12" rx="4" ry="10" fill="none" stroke="#94a3b8" stroke-width="1"/>
</svg>"""

def get_browser_icon(browser: str) -> str:
    name = browser.lower()
    if name.startswith("firefox"):
        return BROWSER_SVG["firefox"]
    return BROWSER_SVG.get(name, BROWSER_SVG_DEFAULT)

EVENT_ICON = {
    "URL_VISIT":        "🔗",
    "DOWNLOAD":         "⬇",
    "FORM_AUTOFILL":    "📝",
    "COOKIE_ACCESS":    "🍪",
    "CREDENTIAL_STORED":"🔐",
}


def esc(s):
    return html.escape(str(s or ""))


class HTMLReporter:
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)

    def generate(self, all_artifacts: dict, timeline: list, meta: dict) -> str:
        out_path = self.output_dir / "baft_report.html"
        content = self._render(all_artifacts, timeline, meta)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(content)
        return str(out_path)

    def _render(self, all_artifacts, timeline, meta):
        generated = meta.get("generated_at", datetime.now().isoformat())[:19].replace("T", " ")
        analyst   = esc(meta.get("analyst", "analyst"))
        browsers  = list(all_artifacts.keys())

        # Stats
        total_history = sum(len(a.get("history", [])) for a in all_artifacts.values())
        total_cookies = sum(len(a.get("cookies", [])) for a in all_artifacts.values())
        total_creds   = sum(len(a.get("credentials", [])) for a in all_artifacts.values())
        total_dl      = sum(len(a.get("downloads", [])) for a in all_artifacts.values())
        high_count    = sum(1 for e in timeline if e.get("severity") == "high")
        med_count     = sum(1 for e in timeline if e.get("severity") == "medium")

        # Sections per browser
        browser_sections = ""
        for browser, artifacts in all_artifacts.items():
            icon = get_browser_icon(browser)
            browser_sections += self._browser_section(browser, icon, artifacts)

        # Timeline rows
        timeline_rows = ""
        for event in timeline[:2000]:  # cap display at 2000
            sev   = event.get("severity", "low")
            color = SEVERITY_COLOR.get(sev, "#22d3ee")
            eicon = EVENT_ICON.get(event.get("event_type", ""), "📌")
            ts    = esc(event.get("timestamp_str", "")[:19].replace("T", " "))
            brow  = esc(event.get("browser", ""))
            etype = esc(event.get("event_type", ""))
            title = esc(event.get("title", ""))[:80]
            url   = esc(event.get("url", ""))[:80]
            detail= esc(event.get("detail", ""))[:100]

            timeline_rows += f"""
            <tr class="tl-row sev-{sev}">
              <td class="ts">{ts}</td>
              <td><span class="badge" style="background:{color}22;color:{color};border:1px solid {color}44">{etype}</span></td>
              <td>{eicon} {brow}</td>
              <td class="title-cell">{title}</td>
              <td class="url-cell">{url}</td>
              <td class="detail-cell">{detail}</td>
            </tr>"""

        targets_list = ""
        for b, p in meta.get("targets", {}).items():
            targets_list += f'<div class="target-item"><span class="target-icon">{get_browser_icon(b)}</span><span class="target-browser">{esc(b)}</span><span class="target-path">{esc(p)}</span></div>'

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>BAFT - Forensic Report</title>
  <style>
    :root {{
      --bg:       #080c14;
      --surface:  #0d1420;
      --surface2: #111827;
      --border:   #1e2d42;
      --border2:  #243447;
      --text:     #cbd5e1;
      --text-dim: #64748b;
      --text-bright: #f1f5f9;
      --cyan:     #22d3ee;
      --cyan-dim: #0891b2;
      --amber:    #f59e0b;
      --red:      #ef4444;
      --green:    #10b981;
      --purple:   #a78bfa;
      --font-mono: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;
      --font-sans: 'Inter', 'Segoe UI', system-ui, sans-serif;
    }}
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      font-size: 14px;
      line-height: 1.6;
      min-height: 100vh;
    }}

    /* ── Header ─────────────────────────────────────── */
    .header {{
      background: linear-gradient(135deg, #0a0f1a 0%, #0d1520 40%, #091220 100%);
      border-bottom: 1px solid var(--border);
      padding: 32px 40px 28px;
      position: relative;
      overflow: hidden;
    }}
    .header::before {{
      content: '';
      position: absolute; inset: 0;
      background:
        radial-gradient(ellipse 600px 200px at 10% 50%, #22d3ee08 0%, transparent 60%),
        radial-gradient(ellipse 400px 300px at 80% 30%, #a78bfa06 0%, transparent 60%);
      pointer-events: none;
    }}
    .header-inner {{ position: relative; z-index: 1; display: flex; justify-content: space-between; align-items: flex-start; }}
    .brand {{ display: flex; align-items: center; gap: 14px; }}
    .brand-icon {{
      width: 44px; height: 44px;
      background: linear-gradient(135deg, var(--cyan) 0%, var(--purple) 100%);
      border-radius: 10px;
      display: flex; align-items: center; justify-content: center;
      font-size: 22px;
    }}
    .brand-text h1 {{
      font-size: 22px; font-weight: 700; color: var(--text-bright);
      letter-spacing: -0.3px;
    }}
    .brand-text p {{ font-size: 12px; color: var(--text-dim); font-family: var(--font-mono); margin-top: 2px; }}
    .meta-block {{ text-align: right; font-size: 12px; color: var(--text-dim); font-family: var(--font-mono); }}
    .meta-block span {{ color: var(--cyan); }}

    /* ── Scan targets ────────────────────────────────── */
    .targets-bar {{
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 12px 40px;
      display: flex; gap: 24px; flex-wrap: wrap; align-items: center;
    }}
    .targets-label {{ font-size: 11px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 1px; }}
    .target-item {{ display: flex; gap: 8px; align-items: center; }}
    .target-icon {{ display: inline-flex; align-items: center; width: 18px; height: 18px; }}
    .target-browser {{ font-size: 13px; color: var(--text-bright); font-weight: 600; text-transform: capitalize; }}
    .target-path {{ font-size: 11px; color: var(--cyan-dim); font-family: var(--font-mono); }}

    /* ── Stat cards ──────────────────────────────────── */
    .stats-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: 12px;
      padding: 24px 40px;
    }}
    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px 18px;
      position: relative;
      overflow: hidden;
    }}
    .stat-card::after {{
      content: '';
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 2px;
      background: var(--accent, var(--cyan));
    }}
    .stat-val {{
      font-size: 28px; font-weight: 700;
      color: var(--text-bright);
      font-family: var(--font-mono);
      line-height: 1;
    }}
    .stat-label {{ font-size: 11px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.8px; margin-top: 6px; }}

    /* ── Section layout ──────────────────────────────── */
    .main {{ padding: 0 40px 60px; }}
    .section {{ margin-top: 36px; }}
    .section-header {{
      display: flex; align-items: center; gap: 10px;
      margin-bottom: 14px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--border);
    }}
    .section-title {{
      font-size: 15px; font-weight: 700; color: var(--text-bright);
    }}
    .section-count {{
      font-size: 11px; color: var(--text-dim);
      background: var(--surface2); border: 1px solid var(--border);
      border-radius: 99px; padding: 1px 8px;
    }}

    /* ── Browser panel ───────────────────────────────── */
    .browser-panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      margin-bottom: 20px;
      overflow: hidden;
    }}
    .browser-header {{
      padding: 14px 20px;
      background: var(--surface2);
      border-bottom: 1px solid var(--border);
      display: flex; align-items: center; gap: 10px;
      cursor: pointer; user-select: none;
    }}
    .browser-header:hover {{ background: #1a2535; }}
    .browser-icon-wrap {{ display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; flex-shrink: 0; }}
    .browser-name {{ font-size: 14px; font-weight: 600; color: var(--text-bright); }}
    .browser-header .section-count {{ margin-left: auto; }}
    .collapse-icon {{ color: var(--text-dim); font-size: 11px; margin-left: 6px; }}
    .browser-body {{ padding: 16px 20px; }}

    /* ── Artifact subsections ────────────────────────── */
    .artifact-group {{ margin-bottom: 20px; }}
    .artifact-title {{
      font-size: 11px; font-weight: 600;
      text-transform: uppercase; letter-spacing: 1px;
      color: var(--cyan);
      margin-bottom: 8px;
    }}

    /* ── Tables ──────────────────────────────────────── */
    .data-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      font-family: var(--font-mono);
    }}
    .data-table th {{
      text-align: left;
      padding: 7px 10px;
      background: var(--surface2);
      color: var(--text-dim);
      border-bottom: 1px solid var(--border2);
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.8px;
      white-space: nowrap;
    }}
    .data-table td {{
      padding: 6px 10px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
      color: var(--text);
      max-width: 320px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}
    .data-table tr:hover td {{ background: #131f30; }}
    .data-table tr:last-child td {{ border-bottom: none; }}

    .url-val {{ color: var(--cyan-dim); }}
    .enc-val {{ color: var(--amber); font-size: 11px; }}
    .flag-yes {{ color: var(--red); }}
    .flag-no {{ color: var(--text-dim); }}
    .typed-yes {{ color: var(--cyan); }}
    .high-danger {{ color: var(--red); font-weight: 700; }}

    /* ── Timeline ────────────────────────────────────── */
    .timeline-wrap {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
    }}
    .tl-controls {{
      padding: 12px 16px;
      background: var(--surface2);
      border-bottom: 1px solid var(--border);
      display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
    }}
    .tl-filter {{
      background: var(--bg);
      border: 1px solid var(--border2);
      color: var(--text);
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 12px;
      font-family: var(--font-mono);
    }}
    .tl-filter:focus {{ outline: 1px solid var(--cyan); border-color: var(--cyan); }}
    .tl-scroll {{ overflow-x: auto; }}
    .tl-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      font-family: var(--font-mono);
    }}
    .tl-table th {{
      text-align: left;
      padding: 8px 12px;
      background: var(--surface2);
      color: var(--text-dim);
      border-bottom: 1px solid var(--border2);
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.8px;
      white-space: nowrap;
      position: sticky; top: 0;
    }}
    .tl-row td {{ padding: 5px 12px; border-bottom: 1px solid var(--border); vertical-align: middle; }}
    .tl-row:hover td {{ background: #131f30; }}
    .tl-row.sev-high td {{ border-left: 2px solid var(--red); }}
    .tl-row.sev-medium td {{ border-left: 2px solid var(--amber); }}
    .tl-row.sev-low td {{ border-left: 2px solid transparent; }}
    .ts {{ color: var(--text-dim); white-space: nowrap; font-size: 11px; }}
    .badge {{
      display: inline-block;
      padding: 1px 7px;
      border-radius: 4px;
      font-size: 10px;
      font-weight: 700;
      white-space: nowrap;
    }}
    .title-cell, .url-cell, .detail-cell {{ max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text); }}
    .url-cell {{ color: var(--cyan-dim); }}
    .detail-cell {{ color: var(--text-dim); font-size: 11px; }}

    /* ── Credentials block ───────────────────────────── */
    .cred-card {{
      background: #0f1820;
      border: 1px solid #2a1f1f;
      border-left: 3px solid var(--amber);
      border-radius: 8px;
      padding: 12px 14px;
      margin-bottom: 8px;
      font-size: 12px;
      font-family: var(--font-mono);
    }}
    .cred-host {{ color: var(--amber); font-weight: 700; font-size: 13px; margin-bottom: 6px; }}
    .cred-row {{ display: flex; gap: 16px; flex-wrap: wrap; color: var(--text-dim); margin-top: 4px; }}
    .cred-key {{ color: var(--text-dim); }}
    .cred-val {{ color: var(--text); }}
    .cred-enc {{ color: var(--amber); font-size: 11px; }}
    .cred-note {{ margin-top: 6px; font-size: 10px; color: var(--text-dim); font-style: italic; }}

    /* ── Extensions ──────────────────────────────────── */
    .ext-card {{
      background: var(--surface2);
      border: 1px solid var(--border2);
      border-left: 3px solid var(--purple);
      border-radius: 8px;
      padding: 12px 16px;
      margin-bottom: 10px;
      font-size: 12px;
    }}
    .ext-row {{
      display: flex;
      align-items: baseline;
      gap: 10px;
      padding: 4px 0;
      border-bottom: 1px solid var(--border);
    }}
    .ext-row:last-child {{ border-bottom: none; }}
    .ext-row-title {{ padding-bottom: 8px; margin-bottom: 2px; border-bottom: 1px solid var(--border2); }}
    .ext-name {{ font-weight: 700; font-size: 14px; color: var(--text-bright); }}
    .ext-version {{ font-size: 11px; color: var(--text-dim); font-family: var(--font-mono); }}
    .ext-label {{
      flex: 0 0 130px;
      font-size: 10px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      color: var(--text-dim);
      padding-top: 2px;
    }}
    .ext-id-val {{ font-family: var(--font-mono); font-size: 12px; color: var(--cyan-dim); }}
    .ext-tags {{ flex: 1; display: flex; flex-wrap: wrap; gap: 4px; }}
    .ext-none {{ font-size: 11px; color: var(--text-dim); font-style: italic; }}
    .perm-tag {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 4px;
      font-size: 11px;
      font-family: var(--font-mono);
      background: #1e2a3a;
      color: var(--cyan-dim);
      border: 1px solid var(--border2);
    }}
    .perm-tag.danger {{ background: #2a1a1a; color: var(--red); border-color: #3a2020; }}

    /* ── Empty state ─────────────────────────────────── */
    .empty {{ color: var(--text-dim); font-size: 12px; padding: 10px 0; font-style: italic; }}

    /* ── Scrollable ──────────────────────────────────── */
    .table-scroll {{ overflow-x: auto; }}
    .table-scroll-fixed {{ max-height: 360px; overflow-y: auto; }}
    ::-webkit-scrollbar {{ width: 6px; height: 6px; }}
    ::-webkit-scrollbar-track {{ background: var(--bg); }}
    ::-webkit-scrollbar-thumb {{ background: var(--border2); border-radius: 3px; }}

    /* ── Footer ──────────────────────────────────────── */
    .footer {{
      margin-top: 60px;
      padding: 20px 40px;
      border-top: 1px solid var(--border);
      display: flex; justify-content: space-between; align-items: center;
      font-size: 11px; color: var(--text-dim);
      font-family: var(--font-mono);
    }}
    .footer a {{ color: var(--cyan-dim); text-decoration: none; }}

    /* ── Nav tabs ────────────────────────────────────── */
    .nav {{ display: flex; gap: 4px; padding: 0 40px; background: var(--surface); border-bottom: 1px solid var(--border); }}
    .nav-tab {{
      padding: 10px 18px;
      font-size: 12px; font-weight: 600;
      color: var(--text-dim);
      cursor: pointer;
      border-bottom: 2px solid transparent;
      transition: color 0.15s, border-color 0.15s;
    }}
    .nav-tab:hover {{ color: var(--text); }}
    .nav-tab.active {{ color: var(--cyan); border-bottom-color: var(--cyan); }}

    /* ── Collapsible ─────────────────────────────────── */
    .collapsible-content {{ }}
    .collapsed .collapsible-content {{ display: none; }}
  </style>
</head>
<body>

<header class="header">
  <div class="header-inner">
    <div class="brand">
      <div class="brand-icon">🔍</div>
      <div class="brand-text">
        <h1>BAFT</h1>
        <p>Forensic Artifact Analysis Report</p>
      </div>
    </div>
    <div class="meta-block">
      <div>Generated: <span>{generated}</span></div>
      <div>Analyst: <span>{analyst}</span></div>
      <div>Tool: <span>BAFT v1.0.0</span></div>
    </div>
  </div>
</header>

<div class="targets-bar">
  <span class="targets-label">Scan Targets</span>
  {targets_list}
</div>

<div class="stats-grid">
  <div class="stat-card" style="--accent:var(--cyan)">
    <div class="stat-val">{total_history:,}</div>
    <div class="stat-label">History Records</div>
  </div>
  <div class="stat-card" style="--accent:var(--purple)">
    <div class="stat-val">{total_cookies:,}</div>
    <div class="stat-label">Cookies</div>
  </div>
  <div class="stat-card" style="--accent:var(--amber)">
    <div class="stat-val">{total_creds:,}</div>
    <div class="stat-label">Credential Blobs</div>
  </div>
  <div class="stat-card" style="--accent:var(--green)">
    <div class="stat-val">{total_dl:,}</div>
    <div class="stat-label">Downloads</div>
  </div>
  <div class="stat-card" style="--accent:var(--red)">
    <div class="stat-val">{high_count:,}</div>
    <div class="stat-label">High Severity Events</div>
  </div>
  <div class="stat-card" style="--accent:var(--amber)">
    <div class="stat-val">{med_count:,}</div>
    <div class="stat-label">Medium Severity Events</div>
  </div>
  <div class="stat-card" style="--accent:var(--cyan)">
    <div class="stat-val">{len(timeline):,}</div>
    <div class="stat-label">Timeline Events</div>
  </div>
  <div class="stat-card" style="--accent:var(--purple)">
    <div class="stat-val">{len(browsers)}</div>
    <div class="stat-label">Browsers Analyzed</div>
  </div>
</div>

<nav class="nav">
  <div class="nav-tab active" onclick="showTab('artifacts')">Artifacts</div>
  <div class="nav-tab" onclick="showTab('timeline')">Timeline ({len(timeline):,})</div>
</nav>

<main class="main">

  <!-- ARTIFACTS TAB -->
  <div id="tab-artifacts">
    <div class="section">
      {browser_sections}
    </div>
  </div>

  <!-- TIMELINE TAB -->
  <div id="tab-timeline" style="display:none">
    <div class="section">
      <div class="section-header">
        <span class="section-title">Unified Event Timeline</span>
        <span class="section-count">Chronological across all browsers</span>
      </div>
      <div class="timeline-wrap">
        <div class="tl-controls">
          <input class="tl-filter" type="text" id="tl-search" placeholder="Filter by URL, event type, browser…" oninput="filterTimeline()">
          <select class="tl-filter" id="tl-sev" onchange="filterTimeline()">
            <option value="">All severity</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select class="tl-filter" id="tl-type" onchange="filterTimeline()">
            <option value="">All event types</option>
            <option value="URL_VISIT">URL Visit</option>
            <option value="DOWNLOAD">Download</option>
            <option value="FORM_AUTOFILL">Form Autofill</option>
            <option value="COOKIE_ACCESS">Cookie Access</option>
            <option value="CREDENTIAL_STORED">Credential Stored</option>
          </select>
          <select class="tl-filter" id="tl-browser" onchange="filterTimeline()">
            <option value="">All browsers</option>
            {"".join(f'<option value="{b}">{b}</option>' for b in browsers)}
          </select>
        </div>
        <div class="tl-scroll" style="max-height:620px;overflow-y:auto;">
          <table class="tl-table">
            <thead>
              <tr>
                <th>Timestamp (UTC)</th>
                <th>Event</th>
                <th>Browser</th>
                <th>Title / File</th>
                <th>URL / Host</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody id="tl-body">
              {timeline_rows}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>

</main>

<footer class="footer">
  <span>BAFT v1.0.0 - <a href="https://github.com/05t3">github.com/05t3</a></span>
  <span>Report generated {generated} UTC · For authorized forensic analysis only.</span>
</footer>

<script>
  function showTab(name) {{
    document.getElementById('tab-artifacts').style.display = name === 'artifacts' ? '' : 'none';
    document.getElementById('tab-timeline').style.display  = name === 'timeline'  ? '' : 'none';
    document.querySelectorAll('.nav-tab').forEach((t,i) => {{
      t.classList.toggle('active', (i === 0 && name === 'artifacts') || (i === 1 && name === 'timeline'));
    }});
  }}

  function filterTimeline() {{
    const q   = document.getElementById('tl-search').value.toLowerCase();
    const sev = document.getElementById('tl-sev').value.toLowerCase();
    const typ = document.getElementById('tl-type').value;
    const brw = document.getElementById('tl-browser').value.toLowerCase();
    document.querySelectorAll('#tl-body .tl-row').forEach(row => {{
      const text  = row.textContent.toLowerCase();
      const rsev  = row.className.includes('sev-high') ? 'high' : row.className.includes('sev-medium') ? 'medium' : 'low';
      const show  = (!q   || text.includes(q))
                 && (!sev || rsev === sev)
                 && (!typ || text.includes(typ.toLowerCase()))
                 && (!brw || text.includes(brw));
      row.style.display = show ? '' : 'none';
    }});
  }}

  function toggleSection(el) {{
    const panel = el.closest('.browser-panel');
    panel.classList.toggle('collapsed');
    el.querySelector('.collapse-icon').textContent = panel.classList.contains('collapsed') ? '▶' : '▼';
  }}
</script>

</body>
</html>"""

    def _browser_section(self, browser, icon, artifacts):
        hist    = artifacts.get("history", [])
        cookies = artifacts.get("cookies", [])
        creds   = artifacts.get("credentials", [])
        creds_dec = artifacts.get("credentials_decrypted", [])
        dls     = artifacts.get("downloads", [])
        forms   = artifacts.get("form_history", [])
        bmarks  = artifacts.get("bookmarks", [])
        exts    = artifacts.get("extensions", []) or artifacts.get("edge_extensions", [])
        typed   = artifacts.get("typed_urls", [])
        searches= artifacts.get("searches", [])
        sessions= artifacts.get("sessions", {})
        prefs   = artifacts.get("preferences", []) or artifacts.get("edge_preferences", [])
        collections = artifacts.get("edge_collections", [])

        total = sum([len(x) if isinstance(x, list) else (1 if x else 0)
                     for x in artifacts.values()])

        return f"""
<div class="browser-panel">
  <div class="browser-header" onclick="toggleSection(this)">
    <span class="browser-icon-wrap">{icon}</span>
    <span class="browser-name">{esc(browser.upper())}</span>
    <span class="section-count">{total:,} records</span>
    <span class="collapse-icon">▼</span>
  </div>
  <div class="browser-body collapsible-content">
    {self._history_table(hist, browser)}
    {self._downloads_table(dls, browser)}
    {self._searches_table(searches, browser)}
    {self._typed_table(typed, browser)}
    {self._cookies_table(cookies, browser)}
    {self._creds_decrypted_block(creds_dec, browser)}
    {self._creds_block(creds, browser)}
    {self._forms_table(forms, browser)}
    {self._bookmarks_table(bmarks, browser)}
    {self._collections_table(collections, browser)}
    {self._extensions_block(exts, browser)}
    {self._sessions_block(sessions, browser)}
    {self._prefs_table(prefs, browser)}
  </div>
</div>"""

    def _history_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:500]:
            url   = esc(r.get("url",""))[:100]
            title = esc(r.get("title",""))[:80]
            ts    = esc((r.get("visit_time") or r.get("last_visit_time") or "")[:19].replace("T"," "))
            vc    = esc(r.get("visit_count",""))
            vtype = esc(r.get("visit_type","").replace("UNKNOWN","?"))
            typed = r.get("typed", False)
            rows += f"""<tr>
              <td class="url-val">{url}</td>
              <td>{title}</td>
              <td>{ts}</td>
              <td>{vc}</td>
              <td>{'<span class="typed-yes">✓</span>' if typed else ''}</td>
              <td>{vtype}</td>
            </tr>"""
        return f"""<div class="artifact-group">
          <div class="artifact-title">📋 Browsing History ({len(records):,} records, showing {min(500,len(records))})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>URL</th><th>Title</th><th>Timestamp (UTC)</th><th>Visits</th><th>Typed</th><th>Type</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _downloads_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:200]:
            path  = esc(r.get("target_path", r.get("filename",""))[:80])
            url   = esc(r.get("url","")[:80])
            ts    = esc((r.get("start_time") or "")[:19].replace("T"," "))
            state = esc(r.get("state",""))
            danger= r.get("danger_type","")
            size  = r.get("received_bytes", r.get("total_bytes", "?"))
            rows += f"""<tr>
              <td class="url-val">{path}</td>
              <td>{url}</td>
              <td>{ts}</td>
              <td>{esc(str(size))}</td>
              <td>{'<span class="high-danger">⚠ '+esc(danger)+'</span>' if danger not in ('NOT_DANGEROUS','0','') else esc(state)}</td>
            </tr>"""
        return f"""<div class="artifact-group">
          <div class="artifact-title">⬇️ Downloads ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Target Path</th><th>URL</th><th>Start Time (UTC)</th><th>Bytes</th><th>State / Danger</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _searches_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:300]:
            term = esc(r.get("search_term",""))
            url  = esc(r.get("url","")[:80])
            ts   = esc((r.get("last_visited") or "")[:19].replace("T"," "))
            rows += f"<tr><td>{term}</td><td class='url-val'>{url}</td><td>{ts}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">🔍 Search Terms ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Search Term</th><th>URL</th><th>Last Searched (UTC)</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _typed_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:200]:
            url = esc(r.get("url","")[:100])
            ts  = esc((r.get("last_visit_time") or "")[:19].replace("T"," "))
            vc  = esc(str(r.get("visit_count","")))
            rows += f"<tr><td class='url-val'>{url}</td><td>{ts}</td><td>{vc}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">⌨️ Typed URLs ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>URL</th><th>Last Typed (UTC)</th><th>Visit Count</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _cookies_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:400]:
            host = esc(r.get("host", r.get("host_key",""))[:50])
            name = esc(r.get("name","")[:40])
            ts   = esc((r.get("last_accessed", r.get("last_access_utc","")) or "")[:19].replace("T"," "))
            sec  = r.get("secure", r.get("is_secure", False))
            http = r.get("httponly", r.get("is_httponly", False))
            ss   = esc(str(r.get("samesite","")))
            rows += f"""<tr>
              <td>{host}</td>
              <td>{name}</td>
              <td>{ts}</td>
              <td>{'<span class="flag-yes">✓</span>' if sec else '<span class="flag-no">✗</span>'}</td>
              <td>{'<span class="flag-yes">✓</span>' if http else '<span class="flag-no">✗</span>'}</td>
              <td>{ss}</td>
            </tr>"""
        return f"""<div class="artifact-group">
          <div class="artifact-title">🍪 Cookies ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Host</th><th>Name</th><th>Last Accessed</th><th>Secure</th><th>HttpOnly</th><th>SameSite</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _collections_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:200]:
            title = esc(r.get("title", "")[:60])
            url   = esc(r.get("url", "")[:100])
            notes = esc(r.get("notes", "")[:60])
            added = esc((r.get("creation_time") or "")[:19].replace("T", " "))
            rows += f"<tr><td>{title}</td><td class='url-val'>{url}</td><td>{notes}</td><td>{added}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">📌 Edge Collections ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Title</th><th>URL</th><th>Notes</th><th>Added</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _creds_decrypted_block(self, records, browser):
        """Intentionally unused - credential plaintext is never displayed.
        Encrypted credential metadata is shown via _creds_block instead."""
        return ""

    def _creds_block(self, records, browser):
        if not records:
            return ""
        cards = ""
        for r in records[:100]:
            host  = esc(r.get("hostname", r.get("origin_url",""))[:80])
            uelem = esc(r.get("username_field", r.get("username_element","?"))[:30])
            tu    = esc(str(r.get("timesUsed", r.get("times_used","?"))))
            tc    = esc((r.get("timeCreated", r.get("date_created","")) or "")[:19].replace("T"," "))
            note  = esc(r.get("note",""))
            cards += f"""<div class="cred-card">
              <div class="cred-host">🔐 {host}</div>
              <div class="cred-row">
                <span><span class="cred-key">username_field:</span> <span class="cred-val">{uelem}</span></span>
                <span><span class="cred-key">password:</span> <span class="cred-enc">** ENCRYPTED BLOB **</span></span>
                <span><span class="cred-key">times_used:</span> <span class="cred-val">{tu}</span></span>
                <span><span class="cred-key">created:</span> <span class="cred-val">{tc}</span></span>
              </div>
              <div class="cred-note">{note}</div>
            </div>"""
        return f"""<div class="artifact-group">
          <div class="artifact-title">🔐 Saved Credentials - Encrypted Blobs ({len(records):,})</div>
          {cards}
        </div>"""

    def _forms_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:200]:
            field = esc(r.get("field_name", r.get("name",""))[:40])
            val   = esc(r.get("value","")[:80])
            uses  = esc(str(r.get("times_used","")))
            last  = esc((r.get("last_used", r.get("date_last_used","")) or "")[:19].replace("T"," "))
            rows += f"<tr><td>{field}</td><td>{val}</td><td>{uses}</td><td>{last}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">📝 Form History / Autofill ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Field Name</th><th>Value</th><th>Uses</th><th>Last Used</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _bookmarks_table(self, records, browser):
        if not records:
            return ""
        rows = ""
        for r in records[:200]:
            name  = esc(r.get("name", r.get("title",""))[:60])
            url   = esc(r.get("url","")[:100])
            added = esc((r.get("date_added","") or "")[:19].replace("T"," "))
            folder= esc(r.get("folder",""))
            rows += f"<tr><td>{name}</td><td class='url-val'>{url}</td><td>{folder}</td><td>{added}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">🔖 Bookmarks ({len(records):,})</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Name</th><th>URL</th><th>Folder</th><th>Date Added</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _extensions_block(self, records, browser):
        if not records:
            return ""
        DANGEROUS_PERMS = {"<all_urls>", "tabs", "webRequest", "webRequestBlocking",
                           "nativeMessaging", "management", "proxy", "cookies",
                           "debugger", "devtools"}
        cards = ""
        for r in records[:50]:
            name  = esc(r.get("name", r.get("id",""))[:80])
            ver   = esc(r.get("version",""))
            eid   = esc(r.get("id",""))
            perms      = r.get("permissions", [])
            host_perms = r.get("host_permissions", [])

            def tag_row(items):
                tags = ""
                for p in items:
                    danger = p in DANGEROUS_PERMS or "<all_urls>" in p
                    tags += f'<span class="perm-tag{" danger" if danger else ""}">{esc(p)}</span>'
                return tags

            perms_html      = tag_row(perms) if perms else '<span class="ext-none">None</span>'
            host_perms_html = tag_row(host_perms) if host_perms else '<span class="ext-none">None</span>'

            cards += f"""<div class="ext-card">
              <div class="ext-row ext-row-title">
                <span class="ext-name">{name}</span><span class="ext-version">v{ver}</span>
              </div>
              <div class="ext-row">
                <span class="ext-label">Extension ID</span>
                <span class="ext-id-val">{eid}</span>
              </div>
              <div class="ext-row">
                <span class="ext-label">Permissions</span>
                <span class="ext-tags">{perms_html}</span>
              </div>
              <div class="ext-row">
                <span class="ext-label">Host permissions</span>
                <span class="ext-tags">{host_perms_html}</span>
              </div>
            </div>"""
        return f"""<div class="artifact-group">
          <div class="artifact-title">🧩 Extensions / Add-ons ({len(records):,})</div>
          {cards}
        </div>"""

    def _sessions_block(self, sessions, browser):
        if not sessions or not isinstance(sessions, dict) or sessions.get("error"):
            return ""
        wcount = sessions.get("window_count", 0)
        windows = sessions.get("windows", [])
        rows = ""
        for wi, win in enumerate(windows):
            for tab in win.get("tabs", [])[:50]:
                url   = esc(tab.get("url","")[:100])
                title = esc(tab.get("title","")[:80])
                depth = tab.get("history_depth", 1)
                rows += f"<tr><td>Win {wi+1}</td><td class='url-val'>{url}</td><td>{title}</td><td>{depth}</td></tr>"
        if not rows:
            return ""
        return f"""<div class="artifact-group">
          <div class="artifact-title">💾 Session Data ({wcount} windows)</div>
          <div class="table-scroll table-scroll-fixed">
            <table class="data-table">
              <thead><tr><th>Window</th><th>URL</th><th>Title</th><th>Nav Depth</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""

    def _prefs_table(self, records, browser):
        if not records:
            return ""
        flagged = [r for r in records if r.get("forensic_flag")]
        if not flagged:
            return ""
        rows = ""
        for r in flagged[:80]:
            key = esc(r.get("key",""))
            val = esc(str(r.get("value",""))[:120])
            rows += f"<tr><td>{key}</td><td>{val}</td></tr>"
        return f"""<div class="artifact-group">
          <div class="artifact-title">⚙️ Forensically Interesting Preferences ({len(flagged)})</div>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr><th>Key</th><th>Value</th></tr></thead>
              <tbody>{rows}</tbody>
            </table>
          </div></div>"""
