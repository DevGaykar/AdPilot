"""Local, in-memory A4 reports. Inputs are existing AdPilot report snapshots."""
from decimal import Decimal as D
from datetime import date
from typing import Annotated, Literal
from io import BytesIO
from pathlib import Path
from threading import Lock

import reportlab
from fastapi import Response
from pydantic import BaseModel, Field, FiniteFloat, model_validator
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from insights import classify

FONT_DIR = Path(reportlab.__file__).parent / "fonts"
for name, file in (("Pilot", "Vera.ttf"), ("PilotBold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))

# ReportLab's dynamic font subsets share state during document generation.
RENDER_LOCK = Lock()
WIDTH, HEIGHT = A4
LEFT, RIGHT = 36, WIDTH - 36
INK, GREEN, MUTE = "#163933", "#087759", "#536961"
LIGHT, LINE = "#EFF6F3", "#D9E6E0"

Metric = Annotated[FiniteFloat, Field(ge=0)]


class Allocation(BaseModel):
    campaign: str = Field(min_length=1, max_length=2000)
    baseline: int = Field(ge=0, le=10**10)
    proposed: int = Field(ge=0, le=10**10)


class Simulation(BaseModel):
    source: str = Field(max_length=500)
    cutoff: date
    target: Metric
    lag: int = Field(ge=0, le=365)
    goal: Literal["conversions", "cpa", "roas"]
    limit: Literal[10, 25, 40]
    rows: list[Allocation] = Field(min_length=1, max_length=500)
    before: tuple[Metric, Metric | None, Metric]
    after: tuple[Metric, Metric | None, Metric]

    @model_validator(mode="after")
    def balanced(self):
        total = sum(r.baseline for r in self.rows)
        if not 0 < total <= 10**10 or total != sum(r.proposed for r in self.rows):
            raise ValueError("Unbalanced budget")
        if any(abs(r.baseline-r.proposed)*100 > self.limit*r.baseline for r in self.rows):
            raise ValueError("Change limit exceeded")
        return self


def number(value, suffix=""):
    if value is None:
        return "n/a"
    return f"{D(str(value)):,.2f}".rstrip("0").rstrip(".") + suffix


def clean(value):
    return " ".join(str(value).replace("₹", "INR ").split())


class Document:
    def __init__(self, title, source, cutoff, lag, target):
        self.buffer = BytesIO()
        self.c = Canvas(self.buffer, pagesize=A4, pageCompression=1)
        self.c.setAuthor("AdPilot")
        self.c.setTitle(title)
        self.title = title
        self.source = source
        self.meta = f"Cutoff {cutoff}   /   Conversion lag {lag} days   /   Target CPA INR {number(target)}"
        self.page()

    def box(self, x, y, w, h, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, HEIGHT-y-h, w, h, radius, stroke=0, fill=1)

    def text(self, x, y, value, size=9, color=INK, bold=False, right=False, width=None):
        font = "PilotBold" if bold else "Pilot"
        text = clean(value)
        if width:
            text = text[:500]
            length = pdfmetrics.stringWidth(text, font, size)
            if length > width:
                size = max(7, size * width / length)
                if pdfmetrics.stringWidth(text, font, size) > width:
                    while pdfmetrics.stringWidth(text+"...", font, size) > width:
                        text = text[:-1]
                    text += "..."
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x, HEIGHT-y, text)

    def page(self):
        if hasattr(self, "y"):
            self.c.showPage()
        self.box(0, 0, WIDTH, 5, GREEN)
        self.box(LEFT, 28, 22, 22, GREEN, 6)
        self.text(42, 44, "A", 13, "#FFFFFF", True)
        self.text(66, 44, "AdPilot", 14, INK, True)
        self.text(RIGHT, 43, "SEARCH ADVERTISING   /   INR", 8, GREEN, True, True)
        self.text(LEFT, 85, self.title, 23, INK, True)
        self.text(LEFT, 106, self.meta, 9, MUTE, width=520)
        self.box(LEFT, 796, RIGHT-LEFT, 1, LINE)
        self.text(LEFT, 814, self.source, 8, MUTE, width=433)
        self.text(RIGHT, 814, f"Page {self.c.getPageNumber():02}", 8, GREEN, True, True)
        self.y = 128

    def ensure(self, height):
        if self.y + height > 780:
            self.page()

    def heading(self, title, reserve=55):
        self.ensure(reserve)
        self.text(LEFT, self.y+13, title, 13, INK, True)
        self.y += 26

    def paragraph(self, text, color=MUTE):
        for line in simpleSplit(clean(text), "Pilot", 9, RIGHT-LEFT):
            while line:
                self.ensure(14)
                n = len(line)
                if pdfmetrics.stringWidth(line, "Pilot", 9) > RIGHT-LEFT:
                    n = min(n, 140)
                    while pdfmetrics.stringWidth(line[:n], "Pilot", 9) > RIGHT-LEFT:
                        n -= 1
                self.text(LEFT, self.y+10, line[:n], 9, color)
                self.y += 14
                line = line[n:]
        self.y += 6

    def stats(self, pairs):
        self.box(LEFT, self.y, RIGHT-LEFT, 74, "#10483D", 10)
        col = (RIGHT-LEFT)/len(pairs)
        for i, (name, value) in enumerate(pairs):
            x = LEFT + col*i
            if i:
                self.box(x, self.y+15, 0.6, 44, "#407064")
            self.text(x+12, self.y+23, name, 8, "#C9E9DB", width=col-20)
            self.text(x+12, self.y+52, value, 16, "#FFFFFF", True, width=col-21)
        self.y += 99

    def table(self, title, headers, rows, widths, left=1):
        def row(values, head=False, shade=False):
            cells = []
            for i, (value, width) in enumerate(zip(values, widths)):
                if head or i >= left:
                    cells.append([value])
                else:
                    lines = simpleSplit(clean(value)[:500], "Pilot", 9, width-14) or ["-"]
                    cells.append(lines[:3]+[" ".join(lines[3:])] if len(lines)>4 else lines)
            height = 25 + 12 * (max(map(len, cells))-1)
            if not head and self.y+height > 780:
                self.page()
                self.heading(title+" (continued)")
                row(headers, True)
            if head or shade:
                self.box(LEFT, self.y, RIGHT-LEFT, height, "#DDEFE7" if head else "#F4F8F6")
            x = LEFT
            for i, (lines, w) in enumerate(zip(cells, widths)):
                for n, line in enumerate(lines):
                    self.text(x+7 if i < left else x+w-7, self.y+16+n*12, line, 8 if head else 9,
                              GREEN if head else INK, head, i >= left, w-14)
                x += w
            self.y += height
        self.heading(title, 115)
        row(headers, True)
        for i, values in enumerate(rows):
            row(values, shade=i % 2 == 1)
        self.y += 15

    def bars(self, title, data):
        if not data:
            return
        data = data[:5]
        self.heading(title, 46+23*len(data))
        peak = max(D(str(v)) for _, v in data) or 1
        for label, value in data:
            self.text(LEFT, self.y+12, label, width=160)
            self.box(205, self.y+4, 254, 9, LIGHT, 4)
            bar = 254*float(D(str(value))/peak)
            if bar:
                self.box(205, self.y+4, bar, 9, GREEN, min(4,bar/2))
            self.text(RIGHT, self.y+12, number(value), 9, INK, True, True, 92)
            self.y += 23
        self.y += 12

    def finish(self):
        self.c.save()
        return self.buffer.getvalue()


def campaign(doc, data, mature, target):
    rows, totals = data["campaigns"], data["totals"]
    doc.stats([(label, number(totals[k], suffix)) for label, k, suffix in [
        ("Spend", "cost_inr", ""), ("Conversions", "conversions", ""),
        ("CPA", "cpa_inr", ""), ("ROAS", "roas", "x")]])
    if not rows:
        doc.paragraph("No mature campaign data was available at this cutoff.")
        return
    days = data["daily"]
    doc.heading("Performance summary")
    doc.paragraph(f"{days[0]['day']} to {days[-1]['day']} across {len(days)} reported days. "
                  f"{number(totals['clicks'])} clicks from {number(totals['impressions'])} impressions "
                  f"produced a click-through rate of {number(totals['ctr_pct'], '%')}. "
                  f"Reported conversion value was INR {number(totals['conversion_value_inr'])}.")
    doc.bars("Largest campaign spends", [(r["campaign"], r["cost_inr"]) for r in rows])
    doc.table("Campaign performance", ["Campaign", "Spend", "Clicks", "Conv.", "CPA", "ROAS"],
              ([r["campaign"], number(r["cost_inr"]), number(r["clicks"]), number(r["conversions"]),
                number(r["cpa_inr"]), number(r["roas"], "x")] for r in rows), [164, 84, 64, 68, 75, 68])
    doc.heading("Where to focus", 95)
    doc.paragraph(f"Recommendations use INR {number(mature['totals']['cost_inr'])} in mature spend. "
                  "ROAS compares revenue with spend. Profitability also depends on margins.")
    flagged = {}
    for r in mature["campaigns"]:
        signal, _ = classify({k: D(str(r[k])) for k in ("cost_inr", "clicks", "conversions")}, D(str(target)))
        if signal in ("no_conversions", "above_target", "growth_test"):
            flagged.setdefault(signal, []).append(r)
    for signal in ("no_conversions", "above_target", "growth_test"):
        if signal not in flagged:
            continue
        rows = sorted(flagged[signal], key=lambda r: -D(str(r["cpa_inr"] or 0)))
        names = ", ".join(clean(r["campaign"])[:55] for r in rows[:3])
        if len(rows) > 3:
            names += f" and {len(rows)-3} more"
        doc.ensure(36)
        if signal == "no_conversions":
            line = f"{names} spent without converting. Check purchase tracking and query intent."
        elif signal == "above_target":
            line = (f"Above target CPA: {names}. Start with {clean(rows[0]['campaign'])[:55]} "
                    f"at INR {number(rows[0]['cpa_inr'])}. Check margins and test landing page relevance.")
        else:
            line = f"Growth candidates: {names}. Check margins before testing a small budget increase."
        doc.paragraph(line, INK)
    if not flagged:
        doc.paragraph("No mature campaign triggered a cost or growth review. Check again after the next conversion window.")


def search(doc, data):
    rows = sorted(data["terms"], key=lambda t: (t["action"] != "Review intent", -D(str(t["mature"]))))
    flags = [t for t in rows if t["action"] == "Review intent"]
    doc.stats([("Reported spend", number(data["reported_inr"])), ("Spend to review", number(data["review_inr"])),
               ("Search terms", len(rows)), ("Flagged", len(flags))])
    doc.heading("Search intent review")
    doc.paragraph("Inspect flagged searches before excluding them. A flag requires at least 20 mature clicks, "
                  "twice the target CPA in mature spend and no recorded conversions. Review spend is not guaranteed savings.")
    doc.bars("Largest flagged amounts", [(t["search_term"], t["mature"]) for t in flags])
    doc.table("Search terms by campaign", ["Search term", "Campaign", "Spend", "Mature", "Action"],
              ([t["search_term"], t["campaign"], number(t["cost"]), number(t["mature"]), t["action"]]
               for t in rows), [141, 113, 65, 65, 139], left=2)
    doc.paragraph("The export may omit some search queries. Use campaign reports to reconcile total spend.")


def decisions(doc, plan):
    doc.page()
    tasks = plan["tasks"]
    doc.stats([(s.capitalize(), sum(t["status"] == s for t in tasks))
               for s in ("pending", "approved", "implemented", "measured", "rejected")])
    doc.heading("Decision register")
    doc.paragraph("Approvals record decisions in AdPilot. Implementation and follow-up results are reported manually.")
    for t in tasks:
        doc.ensure(100)
        doc.box(LEFT, doc.y, RIGHT-LEFT, 24, LIGHT)
        doc.text(LEFT+8, doc.y+16, t["campaign"], 10, INK, True, width=300)
        doc.text(RIGHT-8, doc.y+16, t["priority"]+" priority   /   "+t["status"].upper(), 8, GREEN, True, True)
        doc.y += 30
        doc.paragraph(t["title"] + (" ["+t["term"]+"]" if t.get("term") else "") + ". " + t["instruction"], INK)
        if ai := t["advice"]:
            doc.paragraph(f"AI review ({ai['provider']}). {ai['rationale']} {ai['experiment']} "
                          f"Stop condition: {ai['stop_condition']}")
        if result := t["outcome"]:
            doc.paragraph(f"Through {result['through']}, reported spend was INR {number(result['spend'])} "
                          f"for {number(result['conversions'])} conversions.")
        doc.y += 8


def budget(doc, plan):
    doc.stats([("Period budget", number(sum(r.proposed for r in plan.rows))),
               ("Objective", plan.goal.upper()), ("Change cap", str(plan.limit)+"%")])
    doc.table("Projected results at equal spend", ["Metric", "Baseline", "Scenario"],
              ([label, number(a, unit), number(b, unit)] for label, a, b, unit in
               zip(["Conversions", "CPA", "ROAS"], plan.before, plan.after, ["", "", "x"])), [215,154,154])
    doc.bars("Proposed spend", [(r.campaign, r.proposed) for r in sorted(
        plan.rows, key=lambda r: -r.proposed)])
    doc.table("Budget allocation", ["Campaign", "Baseline", "Scenario", "Change"],
              ([r.campaign, number(r.baseline), number(r.proposed), number(r.proposed-r.baseline)]
               for r in plan.rows), [205,106,106,106])
    doc.paragraph("Budget Lab scenario based on mature spend. The baseline follows historical spend shares. "
                  "Projected conversions and revenue scale with the square root of the spend ratio. "
                  "Estimates assume diminishing returns and are not guaranteed.")


def experiment_comparison(doc, plan):
    experiment = plan["experiment"]
    follow = experiment["followup"]
    observed = follow["totals"] if follow else {}
    doc.page()
    doc.heading("Forecast and follow-up")
    doc.paragraph(f"Baseline data {experiment['baseline_start']} to {experiment['baseline_end']}. "
                  f"Objective: {experiment['goal'].upper()}, change cap: {experiment['limit']}%. "
                  "Estimates assume diminishing returns. Observed results do not establish causation.")
    before = [experiment["budget"], *experiment["before"]]
    after = [experiment["budget"], *experiment["after"]]
    doc.table(
        "Budget experiment comparison", ["Metric", "Historical split", "Scenario forecast", "Observed"],
        ([label, number(a, unit), number(b, unit), number(observed.get(key), unit)]
         for (label, key, unit), a, b in zip(
             [("Spend (INR)", "cost_inr", ""), ("Conversions", "conversions", ""),
              ("CPA (INR)", "cpa_inr", ""), ("ROAS", "roas", "x")], before, after)),
        [135, 128, 132, 128],
    )
    actual = {row["campaign"]: row["cost_inr"] for row in follow["campaigns"]} if follow else {}
    doc.table("Saved allocations (INR)", ["Campaign", "Historical split", "Proposed", "Observed"],
              ([row["campaign"], number(row["baseline"]), number(row["proposed"]),
                number(actual.get(row["campaign"]))] for row in experiment["rows"]),
              [208, 105, 105, 105])
    if follow:
        doc.heading("Follow-up evidence")
        doc.paragraph(f"{follow['source']} | {follow['start']} to {follow['end']} | As of {follow['cutoff']}")
        if follow["note"]:
            doc.paragraph(follow["note"])
        for warning in follow["warnings"]:
            doc.paragraph(warning)
        if follow.get("decision"):
            doc.paragraph(f"Recorded decision: {follow['decision'].capitalize()}. {follow['decision_note']}", INK)
    doc.heading("Experiment history")
    for event in reversed(plan["tasks"][0]["history"]):
        doc.ensure(42)
        doc.paragraph(f"{event['created']} UTC | {event['event'].capitalize()} | {event['note']}")


def render(kind, data, source, cutoff, lag, target, *, mature=None, plan=None):
    titles = {"terms": "Search term audit", "campaigns": "Campaign performance", "budget": "Budget scenario"}
    with RENDER_LOCK:
        doc = Document(titles[kind], source, cutoff, lag, target)
        if kind == "terms":
            search(doc, data)
        elif kind == "budget":
            budget(doc, data)
        else:
            campaign(doc, data, mature or data, target)
        if plan:
            if "experiment" in plan:
                experiment_comparison(doc, plan)
            decisions(doc, plan)
        return doc.finish()


def download(kind, cutoff, content):
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="AdPilot-{kind}-{cutoff}.pdf"',
        "Cache-Control": "no-store"})


def saved(plan, data):
    source = f"Plan #{plan['id']}  /  {plan['title']}"
    if plan["kind"] == "campaigns":
        source = "Mature days only  /  " + source
    return render(plan["kind"], data, source, plan["cutoff"], plan["lag"], plan["target"], plan=plan)
