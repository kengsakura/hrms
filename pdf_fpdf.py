# -*- coding: utf-8 -*-
"""สร้าง PDF รายงานด้วย fpdf2 สำหรับเครื่องที่ไม่มี Edge/Chrome (เช่น เซิร์ฟเวอร์ Vercel)"""
import os
import re

import lookups as L

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fonts")
# หนึ่ง "ก้อนตัวอักษร" ไทย: สระหน้า + พยัญชนะ + สระบนล่าง/วรรณยุกต์ + สระหลัง (ห้ามตัดบรรทัดกลางก้อน)
CLUSTER = re.compile(r"[\u0e40-\u0e44]*.[\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]*[\u0e30\u0e32\u0e33\u0e45]*", re.S)
LH, PAD, LEFT, W1, W2 = 5.6, 1.6, 16, 64, 114
GRAY, BLUE, RED = (51, 51, 51), (60, 60, 204), (217, 83, 79)


def wrap(pdf, text, width):
    fits = lambda s: pdf.get_string_width(s) <= width
    out = []
    for para in str(text).split("\n"):
        line = ""
        for tok in re.findall(r"\S+|\s+", para):
            if fits(line + tok):
                line += tok
                continue
            if tok.isspace() or fits(tok):
                out.append(line.rstrip())
                line = "" if tok.isspace() else tok
                continue
            for c in CLUSTER.findall(tok):
                if line and not fits(line + c):
                    out.append(line.rstrip())
                    line = ""
                line += c
        out.append(line.rstrip())
    return out


def build(r, status_name, today, th):
    from fpdf import FPDF
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(False)
    pdf.add_font("S", "", os.path.join(FONTS, "THSarabunNew.ttf"))
    pdf.add_font("S", "B", os.path.join(FONTS, "THSarabunNew-Bold.ttf"))
    pdf.set_text_shaping(True)
    pdf.set_title("รายงาน " + r["report_no"])
    pdf.add_page()

    pdf.set_fill_color(66, 139, 202)
    pdf.rect(LEFT, 12, W1 + W2, 22, style="F")
    pdf.set_font("S", "", 24)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(LEFT, 14)
    pdf.cell(W1 + W2 - 4, 9, "รหัสรายงานอุบัติการณ์ " + r["report_no"], align="R")
    pdf.set_font("S", "", 21)
    pdf.set_text_color(255, 215, 0)
    pdf.set_xy(LEFT, 23)
    pdf.cell(W1 + W2 - 4, 9, f"[{status_name}]", align="R")
    pdf.set_y(40)

    def val(x):
        return "-" if x in (None, "") else str(x)

    def row(label, value, mark=""):
        pdf.set_font("S", "", 15)
        labels = label.split("\n")
        pdf.set_font("S", "B", 15)
        values = wrap(pdf, val(value), W2 - 2 * PAD - 2)
        h = max(len(labels), len(values)) * LH + 2 * PAD
        y = pdf.get_y()
        if y + h > 297 - 12:
            pdf.add_page()
            y = 12
        pdf.set_draw_color(187, 187, 187)
        pdf.rect(LEFT, y, W1, h)
        pdf.rect(LEFT + W1, y, W2, h)
        pdf.set_font("S", "", 15)
        for i, text in enumerate(labels):
            tail = " :" if i == 0 else ""
            star = mark if i == 0 else ""
            total = pdf.get_string_width(text) + pdf.get_string_width(star) + pdf.get_string_width(tail)
            x = LEFT + W1 - PAD - total
            for part, color in ((text, GRAY), (star, RED), (tail, GRAY)):
                if part:
                    pdf.set_text_color(*color)
                    pdf.set_xy(x, y + PAD + i * LH)
                    pdf.c_margin = 0
                    pdf.cell(pdf.get_string_width(part), LH, part)
                    x += pdf.get_string_width(part)
        pdf.set_font("S", "B", 15)
        pdf.set_text_color(*BLUE)
        for i, text in enumerate(values):
            pdf.set_xy(LEFT + W1 + PAD, y + PAD + i * LH)
            pdf.cell(W2 - 2 * PAD, LH, text)
        pdf.set_y(y + h)

    affected = val(r["affected"])
    if r["affected"] == "รายบุคคล":
        age = f"{r['age_year']} ปี" if r["age_year"] else val(r["age_type"])
        affected += f"   เพศ : {val(r['sex'])}   อายุ : {age}"
    incident = f"{r['incident_code']} :\n{val(r['incident_name'])}"
    if r["sub_incident"]:
        incident += f"\nอุบัติการณ์ย่อย : {r['sub_incident']}"
    row("หน่วยงานที่ค้นพบ\nหรือบันทึกรายงานอุบัติการณ์", r["unit"], " *")
    row("ประเภทสถานที่", r["place_type"], "**")
    row("ชนิดสถานที่เกิดเหตุ", L.place_kind(r["place"]), " **")
    row("สถานที่เกิดเหตุ", r["place"], " *")
    row("รายละเอียดการเกิดเหตุ", r["detail"], "*")
    row("สรุปประเด็นปัญหา/\nการเกิดอุบัติการณ์\n(Agents involved:\nรายละเอียดเหตุการณ์พอสังเขป)", "-", "**")
    row("Key word/สาเหตุหลัก", "-", "**")
    row("เป็นอุบัติการณ์เรื่องใด", incident, "**")
    row("ระดับความรุนแรง", r["severity"], "**")
    row("ผู้ที่ได้รับผลกระทบ", affected, "**")
    row("วันที่เกิดอุบัติการณ์ความเสี่ยง",
        f"{th(r['occurred_date'])}   วันที่ค้นพบ : {th(r['found_date'])}\nวันที่บันทึกรายงาน : {th(r['created_at'])}", "**")
    row("ช่วงเวลาที่เกิดอุบัติการณ์ความเสี่ยง", f"เวร : {val(r['shift'])} หรือ เวลา : {val(r['occurred_time'])}", "**")
    row("แหล่งที่มา/วิธีการค้นพบ", r["source"], "*")
    row("การจัดการเบื้องต้น", r["action"], "*")
    if r["status"] in (2, 3, 4, 6):
        row("วันที่แจ้งเหตุให้ผู้แก้ไขทราบ", "-   วันที่ Login บันทึกการยืนยัน : -", "*")
        row("เป็นการแก้ไขปัญหาระดับ", "-", "*")
        row("กลุ่ม/หน่วยงานหลักที่แก้ไขปัญหา", "-\nมีหน่วยงานร่วมแก้ไขปัญหาหรือไม่ : -", "*")
        row("ข้อเสนอแนะเพื่อการแก้ไขปัญหา", "-")
    row("วันที่ Export", th(today))

    y = pdf.get_y() + 2
    pdf.line(LEFT, y, LEFT + W1 + W2, y)
    pdf.set_font("S", "", 12)
    pdf.set_text_color(119, 119, 119)
    pdf.set_xy(LEFT, y + 1)
    pdf.cell(W1 + W2, 5, "ระบบจำลองเพื่อการฝึกอบรม · เอกสารนี้ไม่ใช่รายงานจากระบบ HRMS จริง")
    return bytes(pdf.output())
