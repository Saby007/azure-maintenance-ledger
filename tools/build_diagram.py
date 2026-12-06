"""Generates docs/images/architecture.svg from the official Azure architecture icons in docs/diagram/icons/.

  python tools/build_diagram.py [--check]

Every icon is embedded as a data URI, so the SVG is self-contained and renders in GitHub, browsers and Office.
--check exits non-zero if the committed SVG differs from what would be generated.
"""

from __future__ import annotations

import argparse
import base64
import sys
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "docs" / "diagram" / "icons"
OUT = ROOT / "docs" / "images" / "architecture.svg"

W, H = 1720, 1110
FONT = "Segoe UI, Helvetica, Arial, sans-serif"
BLUE, GREY, INK, MUTED = "#0078D4", "#8A8886", "#1B1B1B", "#605E5C"

_parts: list[str] = []


def add(s: str) -> None:
    _parts.append(s)


def icon(name: str, x: float, y: float, size: float) -> str:
    data = base64.b64encode((ICONS / f"{name}.svg").read_bytes().replace(b"\r\n", b"\n")).decode()
    return f'<image x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}" href="data:image/svg+xml;base64,{data}"/>'


def text(x: float, y: float, s: str, size: int = 12, weight: str = "400", fill: str = INK, anchor: str = "start") -> str:
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def zone(x: float, y: float, w: float, h: float, label: str, ico: str, fill: str, stroke: str, dash: bool = False) -> None:
    d = ' stroke-dasharray="6 4"' if dash else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{d}/>')
    add(icon(ico, x + 14, y + 10, 24))
    add(text(x + 46, y + 28, label, 13, "600", stroke if stroke != GREY else MUTED))


def card(cx: float, cy: float, w: float, h: float, ico: str, title: str, lines: list[str]) -> None:
    x, y = cx - w / 2, cy - h / 2
    add(f'<rect x="{x:g}" y="{y:g}" width="{w}" height="{h}" rx="8" fill="#FFFFFF" stroke="#C8C6C4" stroke-width="1" filter="url(#shadow)"/>')
    add(icon(ico, cx - 22, y + 12, 44))
    add(text(cx, y + 74, title, 13, "600", anchor="middle"))
    for i, ln in enumerate(lines):
        add(text(cx, y + 91 + 14 * i, ln, 11, fill=MUTED, anchor="middle"))


def arrow(points: list[tuple[float, float]], dashed: bool = False, color: str = BLUE) -> None:
    d = "M" + " L".join(f"{x:g},{y:g}" for x, y in points)
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    marker = "arrow-grey" if dashed else "arrow"
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>')


def badge(x: float, y: float, n: int) -> None:
    add(f'<circle cx="{x:g}" cy="{y:g}" r="11" fill="{BLUE}" stroke="#FFFFFF" stroke-width="2"/>')
    add(text(x, y + 4, str(n), 12, "700", "#FFFFFF", "middle"))


def build() -> str:
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">')
    add('<defs>'
        '<filter id="shadow" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-opacity="0.12"/></filter>'
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{BLUE}"/></marker>'
        f'<marker id="arrow-grey" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker>'
        '</defs>')
    add(f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>')
    add(text(40, 46, "Azure Maintenance Ledger: architecture", 26, "600"))
    add(text(40, 72, "A durable history of Azure Service Health and Resource Health, deployed in the customer's own tenant. "
                     "Managed identity only, no storage account, no keys.", 13, fill=MUTED))

    # ---- zones
    zone(40, 100, 300, 520, "Each target subscription", "subscriptions", "#F3F9FD", BLUE)
    zone(40, 650, 300, 330, "Public internet", "globe", "#FAFAFA", GREY, dash=True)
    zone(380, 100, 1090, 700, "Resource group rg-azure-maintenance-ledger (customer tenant)", "resource-groups", "#F8FAFC", BLUE)

    # ---- subscription side
    card(190, 205, 200, 120, "activity-log", "Activity Log", ["ServiceHealth + ResourceHealth", "events"])
    card(190, 350, 200, 120, "diagnostic-settings", "Diagnostic setting", ["aml-export", "(never overwrites others)"])
    card(190, 520, 200, 120, "resource-graph", "Resource Graph + ARM REST", ["events, inventory,", "VM annotations, history"])
    arrow([(190, 265), (190, 290)])

    # ---- public side
    card(190, 750, 200, 120, "globe", "Azure status history", ["public post-incident", "reviews (PIRs), optional"])
    card(190, 900, 200, 120, "code", "GitHub", ["source of the image build", "(fork or pin a commit)"])

    # ---- collector job
    add('<rect x="410" y="430" width="260" height="200" rx="8" fill="#FFFFFF" stroke="#C8C6C4" filter="url(#shadow)"/>')
    for name, cx, cap in (("container-apps-environment", 460, "Environment"), ("container-app-job", 540, "Job"), ("managed-identity", 620, "Identity")):
        add(icon(name, cx - 20, 450, 40))
        add(text(cx, 508, cap, 10, fill=MUTED, anchor="middle"))
    add(text(540, 548, "Collector: aml-collect", 13, "600", anchor="middle"))
    add(text(540, 565, "Container Apps Job, hourly at :15 UTC", 11, fill=MUTED, anchor="middle"))
    add(text(540, 579, "consumption profile, no storage account", 11, fill=MUTED, anchor="middle"))
    add(text(540, 593, "image from the registry, runs what is due", 11, fill=MUTED, anchor="middle"))

    # ---- registry
    card(540, 730, 200, 120, "container-registry", "Container Registry", ["Basic, aml-collector:v1", "pull via user-assigned identity"])

    # ---- ingest and store
    card(820, 530, 170, 120, "data-collection-rule", "Data Collection Rule", ["Direct, Logs Ingestion API", "aml-dcr"])
    card(820, 300, 240, 150, "log-analytics", "Log Analytics workspace", ["aml-law, Analytics plan", "AzureActivity + 9 custom _CL tables", "730-day retention, daily cap"])

    # ---- present
    card(1100, 300, 200, 120, "query-pack", "KQL functions", ["AzMaintenance_*", "dedupe, classify, intervals"])
    card(1360, 200, 170, 110, "workbook", "Azure Workbook", ["8 tabs"])
    card(1360, 360, 170, 110, "alerts", "Stale-ingest alert", ["optional e-mail"])
    card(1360, 520, 170, 110, "files", "Quarterly report", ["HTML + XLSX"])
    card(1610, 200, 140, 120, "users", "Viewers", ["Reader on the workbook", "+ Log Analytics Reader"])

    # ---- flows
    arrow([(290, 320), (700, 320)])
    add(text(500, 312, "Activity Log export", 11, fill=MUTED, anchor="middle"))
    arrow([(410, 520), (290, 520)])
    arrow([(670, 530), (735, 530)])
    arrow([(820, 470), (820, 375)])
    add(text(832, 428, "Logs Ingestion API", 11, fill=MUTED))
    arrow([(410, 600), (365, 600), (365, 750), (290, 750)])
    add(text(296, 742, "monthly", 11, fill=MUTED))
    arrow([(290, 900), (540, 900), (540, 790)])
    add(text(455, 892, "built once", 11, fill=MUTED, anchor="middle"))
    arrow([(540, 670), (540, 630)])
    add(text(556, 655, "pull image", 11, fill=MUTED))
    arrow([(540, 430), (540, 360), (700, 360)], dashed=True)
    add(text(560, 352, "state + watermarks", 11, fill=MUTED))
    arrow([(940, 300), (1000, 300)])
    for y in (200, 360, 520):
        arrow([(1200, 300), (1237, 300), (1237, y), (1275, y)])
    arrow([(1540, 200), (1445, 200)])
    add(text(1492, 190, "view", 11, fill=MUTED, anchor="middle"))

    for x, y, n in [(400, 320, 1), (365, 900, 2), (540, 650, 3), (350, 520, 4), (702, 530, 5), (820, 425, 5),
                    (365, 675, 6), (540, 395, 7), (970, 300, 8), (1237, 250, 8)]:
        badge(x, y, n)
    # ---- legend
    add('<rect x="580" y="825" width="1110" height="270" rx="10" fill="#FFFFFF" stroke="#C8C6C4"/>')
    add(text(604, 855, "How it works", 15, "600"))
    steps = [
        "Each target subscription exports Service Health and Resource Health events from its Activity Log to the workspace (AzureActivity table, free ingestion).",
        "At deployment, once: a registry task builds the collector image from a pinned GitHub commit and stores it in the customer's own registry.",
        "Every hour the job pulls that image with a user-assigned identity (AcrPull only). No GitHub or PyPI access is needed at run time.",
        "The job queries Resource Graph and the ARM REST APIs with its managed identity (Reader on each subscription): events, inventory, VM annotations, history.",
        "The job sends rows to the Data Collection Rule (Monitoring Metrics Publisher), which writes them to the workspace's custom tables. Ingestion is append-only and idempotent.",
        "Monthly and optional: public post-incident reviews from the Azure status site.",
        "The job reads its watermarks and step markers back from the workspace (Log Analytics Reader).",
        "KQL functions deduplicate, classify planned and unplanned, and compute downtime and availability. The Workbook, the stale-ingest alert and the quarterly report read them.",
    ]
    for i, s in enumerate(steps):
        col, row = divmod(i, 4)
        x, y = 604 + col * 545, 888 + row * 54
        add(f'<circle cx="{x + 11}" cy="{y - 4}" r="11" fill="{BLUE}"/>')
        add(text(x + 11, y, str(i + 1), 12, "700", "#FFFFFF", "middle"))
        for j, ln in enumerate(textwrap.wrap(s, 74)):
            add(text(x + 32, y + 15 * j, ln, 12, fill=INK))
    add(text(W - 30, H - 14, "Icons: Microsoft Azure Architecture Icons. Generated by tools/build_diagram.py.", 10, fill=MUTED, anchor="end"))
    add("</svg>")
    return "\n".join(_parts) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    svg = build()
    if a.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != svg:
            print("docs/images/architecture.svg is out of date: run python tools/build_diagram.py")
            return 1
        print("architecture diagram is up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg, encoding="utf-8", newline="\n")
    print(f"wrote {OUT} ({len(svg)} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
