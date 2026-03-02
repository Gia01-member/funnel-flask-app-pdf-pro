from __future__ import annotations

import csv
import io
import json
import os
from dataclasses import dataclass
from typing import Dict, List, Tuple

from flask import Flask, Response, render_template, request, send_file

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

app = Flask(__name__)

LAYERS = ["潜在層", "準顕在層", "顕在層", "コア層"]

FONT_PATH = os.path.join(os.path.dirname(__file__), "NotoSansJP-VariableFont_wght.ttf")
pdfmetrics.registerFont(TTFont("NotoSansJP", FONT_PATH))

def safe_div(a: float, b: float) -> float:
    if b == 0:
        return 0.0
    return a / b

def load_presets():
    with open("presets.json", "r", encoding="utf-8") as f:
        return json.load(f)

@dataclass
class LayerInput:
    cpc: float
    ctr: float
    cvr: float

def calc_funnel(target_cv, alloc, inputs):
    rows = []
    totals = {"cv":0,"clicks":0,"imps":0,"budget":0}
    for layer in LAYERS:
        a = alloc.get(layer,0)
        li = inputs[layer]
        layer_cv = target_cv * a
        clicks = safe_div(layer_cv, li.cvr)
        imps = safe_div(clicks, li.ctr)
        cpa = safe_div(li.cpc, li.cvr)
        budget = clicks * li.cpc
        rows.append((layer,a,layer_cv,li.cpc,li.ctr,li.cvr,cpa,clicks,imps,budget))
        totals["cv"] += layer_cv
        totals["clicks"] += clicks
        totals["imps"] += imps
        totals["budget"] += budget
    return rows, totals

@app.route("/")
def home():
    return "PDF Pro version running."

@app.route("/report.pdf", methods=["POST"])
def report_pdf():
    presets = load_presets()
    preset_name = list(presets.keys())[0]
    alloc = presets[preset_name]["alloc"]

    target_cv = 20
    inputs = {
        "潜在層": LayerInput(100,0.01,0.005),
        "準顕在層": LayerInput(150,0.02,0.015),
        "顕在層": LayerInput(300,0.04,0.03),
        "コア層": LayerInput(200,0.08,0.08)
    }

    rows, totals = calc_funnel(target_cv, alloc, inputs)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    styleN = styles["Normal"]
    styleN.fontName = "NotoSansJP"
    story = []

    # Logo if exists
    logo_path = os.path.join(os.path.dirname(__file__), "static", "logo.png")
    if os.path.exists(logo_path):
        story.append(Image(logo_path, width=120, height=40))
        story.append(Spacer(1,10))

    story.append(Paragraph("ファネル逆算レポート", styleN))
    story.append(Spacer(1,10))

    data = [["層","配分","CV","CPC","CTR","CVR","CPA","Click","imp","広告費"]]
    for r in rows:
        data.append([
            r[0], f"{r[1]*100:.1f}%", f"{r[2]:.1f}",
            f"¥{int(r[3])}", f"{r[4]*100:.1f}%",
            f"{r[5]*100:.1f}%", f"¥{int(r[6])}",
            f"{int(r[7])}", f"{int(r[8])}",
            f"¥{int(r[9])}"
        ])

    table = Table(data)
    table.setStyle(TableStyle([
        ("FONTNAME",(0,0),(-1,-1),"NotoSansJP"),
        ("GRID",(0,0),(-1,-1),0.5,colors.grey)
    ]))

    story.append(table)
    doc.build(story)

    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="funnel_report.pdf", mimetype="application/pdf")

if __name__ == "__main__":
    app.run()
