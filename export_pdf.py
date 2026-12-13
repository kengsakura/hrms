# -*- coding: utf-8 -*-
"""สร้างไฟล์ PDF ของรายงานอุบัติการณ์ (จัดหน้าเลียนแบบไฟล์ที่ดาวน์โหลดจากระบบ)
ใช้ Microsoft Edge หรือ Google Chrome ที่มีในเครื่องแปลง HTML เป็น PDF จึงแสดงภาษาไทยได้ถูกต้อง
"""
import base64, os, re, shutil, subprocess, tempfile, time
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import lookups as L
import pdf_fpdf

BASE = os.path.dirname(os.path.abspath(__file__))
SHORT_STATUS = {1: "รอยืนยัน", 2: "ยืนยันแล้ว", 3: "ยืนยันแล้ว", 4: "ยืนยันแล้ว", 5: "ไม่ใช่อุบัติการณ์", 6: "ยืนยันแล้ว"}


def today_iso():
    return datetime.now(timezone(timedelta(hours=7))).date().isoformat()


def file_name(r):
    name = f"ระดับ {r['severity']} ({r['place']}) {SHORT_STATUS.get(r['status'], '')}"
    return re.sub(r'[\\/:*?"<>|]+', "-", name).strip() + ".pdf"


def find_browser():
    roots = [os.environ.get(k) for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
    subs = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"]
    paths = [os.environ.get("PDF_BROWSER")] + [os.path.join(r, s) for s in subs for r in roots if r]
    paths += [shutil.which(n) for n in ("msedge", "google-chrome", "chromium", "chrome")]
    return next((p for p in paths if p and os.path.isfile(p)), None)


def th(iso):
    return "/".join(reversed(iso.split("-"))) if iso else "-"


def v(x):
    if x in (None, ""):
        return "-"
    return "<b>" + escape(str(x)).replace("\n", "<br>") + "</b>"


def font_face(file, weight):
    data = base64.b64encode((Path(BASE) / "static" / "fonts" / file).read_bytes()).decode()
    return f"@font-face{{font-family:S;font-weight:{weight};src:url(data:font/ttf;base64,{data})}}"


def build_html(r):
    req, std = '<i>*</i>', '<i>**</i>'

    def row(label, value):
        return f"<tr><th>{label} :</th><td>{value}</td></tr>"

    affected = v(r["affected"])
    if r["affected"] == "รายบุคคล":
        age = r["age_type"] or "-"
        if r["age_year"]:
            age = f"{r['age_year']} ปี"
        affected += f" &nbsp; เพศ : {v(r['sex'])} &nbsp; อายุ : {v(age)}"
    rows = [
        row(f"หน่วยงานที่ค้นพบ<br>หรือบันทึกรายงานอุบัติการณ์ {req}", v(r["unit"])),
        row(f"ประเภทสถานที่{std}", v(r["place_type"])),
        row(f"ชนิดสถานที่เกิดเหตุ {std}", v(L.place_kind(r["place"]))),
        row(f"สถานที่เกิดเหตุ {req}", v(r["place"])),
        row(f"รายละเอียดการเกิดเหตุ{req}", v(r["detail"])),
        row(f"สรุปประเด็นปัญหา/<br>การเกิดอุบัติการณ์{std}<br><small>(Agents involved:<br>รายละเอียดเหตุการณ์พอสังเขป)</small>", "-"),
        row(f"Key word/สาเหตุหลัก{std}", "-"),
        row(f"เป็นอุบัติการณ์เรื่องใด{std}", v(f"{r['incident_code']} :") + "<br>" + v(r["incident_name"])
            + (f"<br>อุบัติการณ์ย่อย : {v(r['sub_incident'])}" if r["sub_incident"] else "")),
        row(f"ระดับความรุนแรง{std}", v(r["severity"])),
        row(f"ผู้ที่ได้รับผลกระทบ{std}", affected),
        row(f"วันที่เกิดอุบัติการณ์ความเสี่ยง{std}", f"{v(th(r['occurred_date']))} วันที่ค้นพบ{req} : {v(th(r['found_date']))} "
            f"วันที่บันทึกรายงาน :<br>{v(th(r['created_at']))}"),
        row(f"ช่วงเวลาที่เกิดอุบัติการณ์ความเสี่ยง{std}", f"เวร : {v(r['shift'])} หรือ เวลา : {v(r['occurred_time'])}"),
        row(f"แหล่งที่มา/วิธีการค้นพบ{req}", v(r["source"])),
        row(f"การจัดการเบื้องต้น{req}", v(r["action"])),
    ]
    # ส่วนของผู้ยืนยัน: มีเฉพาะรายงานที่ยืนยันแล้ว (ระบบจำลองไม่มีขั้นตอนกรอก จึงเว้นไว้)
    if r["status"] in (2, 3, 4, 6):
        rows += [
            row(f"วันที่แจ้งเหตุให้ผู้แก้ไขทราบ{req}", "- &nbsp; วันที่ Login บันทึกการยืนยัน : -"),
            row(f"เป็นการแก้ไขปัญหาระดับ{req}", "-"),
            row(f"กลุ่ม/หน่วยงานหลักที่แก้ไขปัญหา{req}", "-<br>มีหน่วยงานร่วมแก้ไขปัญหาหรือไม่ : -"),
            '<tr><td colspan="2"><table class="co"><tr><th>กลุ่ม/หน่วยงานร่วม</th><th>ข้อเสนอแนะ/แนวทางการแก้ไขความเสี่ยง</th>'
            '<th>เอกสารประกอบ</th></tr><tr><td>-</td><td></td><td></td></tr></table></td></tr>',
            row("ข้อเสนอแนะเพื่อการแก้ไขปัญหา", "-"),
        ]
    rows.append(row("วันที่ Export", v(th(today_iso()))))
    status = escape(r["status_name"])
    return f"""<!DOCTYPE html><html lang="th"><head><meta charset="utf-8"><title>รายงาน {escape(r['report_no'])}</title><style>
{font_face("THSarabunNew.ttf", 400)}{font_face("THSarabunNew-Bold.ttf", 700)}
@page{{size:A4;margin:12mm 16mm}}
body{{font-family:S,sans-serif;font-size:15pt;line-height:1.05;color:#333;margin:0;-webkit-print-color-adjust:exact}}
.head{{background:#428bca;color:#fff;text-align:right;padding:14px 14px 8px;font-size:24pt;margin-bottom:16px}}
.head div{{color:#ffd700;font-size:21pt}}
table{{border-collapse:collapse;width:100%}}
tr{{page-break-inside:avoid}}
th,td{{border:1px solid #bbb;padding:4px 8px;vertical-align:top}}
th{{width:36%;text-align:right;font-weight:400}}
td{{white-space:pre-wrap;overflow-wrap:anywhere}}
td b{{color:#3c3ccc}}
i{{font-style:normal;color:#d9534f}}
small{{font-size:12pt}}
.co th{{width:auto;text-align:left;font-weight:700}}
footer{{border-top:1px solid #ddd;margin-top:8px;padding-top:4px;font-size:12pt;color:#777}}
</style></head><body>
<div class="head">รหัสรายงานอุบัติการณ์ {escape(r['report_no'])}<div>[{status}]</div></div>
<table>{''.join(rows)}</table>
<footer>ระบบจำลองเพื่อการฝึกอบรม · เอกสารนี้ไม่ใช่รายงานจากระบบ HRMS จริง</footer>
</body></html>"""


def make_pdf(r):
    browser = find_browser()
    if not browser:
        try:
            return pdf_fpdf.build(r, r["status_name"], today_iso(), th)
        except ImportError as e:
            raise RuntimeError("ไม่พบ Microsoft Edge หรือ Google Chrome สำหรับสร้างไฟล์ PDF") from e
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src, out = Path(tmp) / "report.html", Path(tmp) / "report.pdf"
        src.write_text(build_html(r), encoding="utf-8")
        try:
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                            f"--user-data-dir={Path(tmp) / 'profile'}", "--no-pdf-header-footer",
                            f"--print-to-pdf={out}", src.as_uri()], timeout=60, capture_output=True)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError("สร้างไฟล์ PDF ไม่สำเร็จ ลองอีกครั้ง") from e
        for _ in range(50):
            if out.is_file() and out.read_bytes().rstrip().endswith(b"%%EOF"):
                return out.read_bytes()
            time.sleep(0.2)
    raise RuntimeError("สร้างไฟล์ PDF ไม่สำเร็จ ลองอีกครั้ง")
