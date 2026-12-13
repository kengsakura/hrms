"""ระบบจำลอง HRMS สำหรับฝึกอบรม (ไม่ใช่ระบบจริง)
รัน:  python server.py      แล้วเปิด http://localhost:8000
ในเครื่อง: ใช้ Python มาตรฐาน + SQLite ไม่ต้องติดตั้งอะไรเพิ่ม
ออนไลน์ (Vercel + Supabase): ดู api/index.py, database.py, vercel.json
"""
import hashlib, json, os, re, secrets, sys, traceback
from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")

sys.path.insert(0, BASE)
import database  # noqa: E402
import lookups as L  # noqa: E402
from database import db  # noqa: E402
import export_pdf  # noqa: E402

OVERDUE_DAYS = 30
SESSION_HOURS = 12
TZ = timezone(timedelta(hours=7))  # เวลาไทย (เซิร์ฟเวอร์ออนไลน์ใช้ UTC)
ONLINE = bool(os.environ.get("VERCEL"))


def now():
    return datetime.now(TZ)


def today_th():
    return now().date()


def overdue_before():
    """บันทึกก่อนวันนี้ = อยู่ในระบบนานมากกว่า 30 วัน"""
    return (today_th() - timedelta(days=OVERDUE_DAYS)).isoformat()


def hpw(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 50000).hex()


def checkpw(pw, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(hpw(pw, salt), stored)


def init_db(reset=False):
    if reset and not database.PG_URL and os.path.exists(database.SQLITE_FILE):
        os.remove(database.SQLITE_FILE)
    with db() as con:
        con.lock()
        con.create_tables()
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            add = "INSERT INTO users(username,password,fullname,unit,role) VALUES(?,?,?,?,?)"
            first_pw = os.environ.get("SEED_PASSWORD") or "1234"  # ตั้ง SEED_PASSWORD เมื่อเปิดออนไลน์
            con.execute(add, ("trainer", hpw(first_pw), "ผู้สอน (ผู้ดูแลระบบจำลอง)", L.UNITS[0], "admin"))
            for i in range(1, 41):
                con.execute(add, (f"user{i:02d}", hpw(first_pw), f"ผู้เข้าอบรม {i:02d}",
                                  L.UNITS[(i - 1) % len(L.UNITS)], "user"))
            seed_reports(con)


_ready = False


def ensure_db():
    """บนเซิร์ฟเวอร์ไม่มีขั้นตอนเริ่มระบบ จึงสร้างตารางตอนมีคำขอแรก"""
    global _ready
    if not _ready:
        init_db()
        _ready = True


def seed_reports(con):
    """รายงานตัวอย่าง ให้หน้าหลักและหน้าติดตามมีข้อมูลตั้งแต่เริ่ม"""
    # (รหัส, อุบัติการณ์ย่อย, ระดับ, สถานะ, สถานที่, บันทึกมาแล้วกี่วัน)
    samples = [
        ("CPP405", "ลื่นล้มในห้องน้ำ", "E", 1, "หอผู้ป่วยใน (IPD)", 45),
        ("CPM204", "", "C", 2, "ห้องจ่ายยา", 60),
        ("GPE207", "", "2", 4, "ลานจอดรถ", 90),
        ("CPP101", "ใบ QN ไม่ตรงกับตัวผู้ป่วย", "B", 1, "ห้องบัตร/เวชระเบียน", 0),
        ("CPM205", "", "C", 2, "หอผู้ป่วยใน (IPD)", 0),
        ("CPE203", "", "E", 3, "ห้องฉุกเฉิน (ER)", 0),
        ("GOI204", "", "2", 4, "งานซ่อมบำรุง", 0),
        ("CPP205", "", "D", 5, "ห้องปฏิบัติการ (Lab)", 0),
        ("CPI201", "", "F", 6, "หอผู้ป่วยใน (IPD)", 0),
        ("GOS201", "", "3", 1, "ลานจอดรถ", 0),
    ]
    for n, (code, sub, sev, st, place, age) in enumerate(samples, 1):
        day = today_th() - timedelta(days=age)
        con.execute("""INSERT INTO reports(report_no,created_at,user_id,unit,place_type,place,detail,
            incident_code,sub_incident,severity,affected,sex,age_type,age_year,occurred_date,found_date,
            shift,occurred_time,source,action,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (next_no(con, day), day.isoformat(), 1, L.UNITS[n % len(L.UNITS)], L.PLACE_TYPES[0], place,
                     "ตัวอย่างรายงานสำหรับการฝึก", code, sub, sev, "รายบุคคล", "หญิง",
                     "อายุตั้งแต่ 1 ปีขึ้นไป", 40 + n, day.isoformat(), day.isoformat(), L.SHIFTS[0], "", L.SOURCES[0],
                     "แจ้งหัวหน้าเวรและแก้ไขเบื้องต้นแล้ว", st))


def next_no(con, day=None):
    # รูปแบบเดียวกับในวิดีโอ: ปี ค.ศ. 2 หลัก + เดือน 2 หลัก + ลำดับ 6 หลัก เช่น 2502000052
    prefix = (day or now()).strftime("%y%m")
    row = con.execute("SELECT MAX(report_no) FROM reports WHERE report_no LIKE ?", (prefix + "%",)).fetchone()
    seq = int(row[0][4:]) + 1 if row[0] else 1
    return f"{prefix}{seq:06d}"


REQUIRED = {
    "unit": "หน่วยงานที่ค้นพบ/บันทึกรายงานอุบัติการณ์", "place_type": "ประเภทสถานที่",
    "place": "สถานที่เกิดเหตุ", "detail": "รายละเอียดการเกิดเหตุ", "incident_code": "เป็นอุบัติการณ์เรื่องใด",
    "severity": "ระดับความรุนแรง", "affected": "ผู้ได้รับผลกระทบ", "occurred_date": "วันที่เกิดอุบัติการณ์",
    "found_date": "วันที่ค้นพบว่าเกิดอุบัติการณ์", "source": "แหล่งที่มา/วิธีการค้นพบอุบัติการณ์",
    "action": "การจัดการเบื้องต้น",
}


def validate(d):
    errs = {}
    for k, label in REQUIRED.items():
        if not str(d.get(k, "")).strip():
            errs[k] = f"กรุณาระบุ {label}"
    if not d.get("shift") and not d.get("occurred_time"):
        errs["shift"] = "กรุณาระบุช่วงเวลาที่เกิดอุบัติการณ์ (เวร) หรือเวลา"
    if d.get("affected") == "รายบุคคล":
        if not d.get("sex"):
            errs["sex"] = "กรุณาระบุเพศ"
        if not d.get("age_type"):
            errs["age_type"] = "กรุณาระบุอายุ"
        elif d.get("age_type") == "อายุตั้งแต่ 1 ปีขึ้นไป":
            try:
                if int(d.get("age_year")) < 1:
                    raise ValueError
            except (TypeError, ValueError):
                errs["age_type"] = "กรุณาระบุอายุเป็นปี (ตั้งแต่ 1 ปีขึ้นไป)"
    today = today_th().isoformat()
    od, fd = d.get("occurred_date", ""), d.get("found_date", "")
    if fd and fd > today:
        errs["found_date"] = "วันที่ค้นพบต้องไม่เกินวันที่ปัจจุบัน"
    if od and od > today:
        errs["occurred_date"] = "วันที่เกิดอุบัติการณ์ต้องไม่เกินวันที่ปัจจุบัน"
    if od and fd and fd < od:
        errs["found_date"] = "วันที่ค้นพบต้องไม่ก่อนวันที่เกิดอุบัติการณ์"
    code = d.get("incident_code", "")
    sev = d.get("severity", "")
    if code and sev:
        allowed = L.CLINICAL_LEVELS if L.is_clinical(code) else L.GENERAL_LEVELS
        if sev not in [x[0] for x in allowed]:
            errs["severity"] = "ระดับความรุนแรงไม่ตรงกับกลุ่มของอุบัติการณ์ที่เลือก"
    return errs


FIELDS = ["unit", "place_type", "place", "detail", "detail_file", "incident_code", "sub_incident",
          "severity", "affected", "sex", "age_type", "age_year", "occurred_date", "found_date", "shift",
          "occurred_time", "source", "action", "action_file"]


def report_dict(r):
    d = dict(r)
    d["status_name"] = L.STATUSES.get(d["status"], "")
    d["incident_name"] = L.incident_name(d["incident_code"])
    return d


class H(BaseHTTPRequestHandler):
    server_version = "HRMS-SIM/1.0"

    def log_message(self, fmt, *a):
        sys.stderr.write("  " + (fmt % a) + "\n")

    # ---------- helpers ----------
    def send_json(self, obj, code=200, cookie=None):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def send_pdf(self, report):
        try:
            data = export_pdf.make_pdf(report)
        except RuntimeError as e:
            return self.send_json({"error": str(e)}, 500)
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", "attachment; filename=\"report-%s.pdf\"; filename*=UTF-8''%s"
                         % (report["report_no"], quote(export_pdf.file_name(report))))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def user(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        sid = c["sid"].value if "sid" in c else None
        if not sid:
            return None
        with db() as con:
            r = con.execute("SELECT u.id,u.username,u.fullname,u.unit,u.role FROM sessions s "
                            "JOIN users u ON u.id=s.user_id WHERE s.sid=? AND s.expires>?",
                            (sid, now().isoformat())).fetchone()
        return dict(r) if r else None

    def need_user(self):
        u = self.user()
        if not u:
            self.send_json({"error": "กรุณาเข้าสู่ระบบ"}, 401)
        return u

    def guarded(self, route):
        try:
            if self.path.startswith("/api/") and self.path.split("?")[0] != "/api/lookups":
                if ONLINE and not database.PG_URL:
                    return self.send_json({"error": "ยังไม่ได้เชื่อมฐานข้อมูล Supabase"}, 503)
                ensure_db()
            route()
        except Exception:
            traceback.print_exc()
            self.send_json({"error": "ระบบขัดข้อง ลองอีกครั้ง"}, 500)

    def do_GET(self):
        self.guarded(self.get)

    def do_POST(self):
        self.guarded(self.post)

    # ---------- routes ----------
    def get(self):
        p = urlparse(self.path)
        path = p.path
        if not path.startswith("/api/"):
            return self.static(path)
        if path == "/api/me":
            return self.send_json({"user": self.user()})
        if path == "/api/lookups":
            return self.send_json(L.as_dict())
        u = self.need_user()
        if not u:
            return
        q = parse_qs(p.query)
        if path == "/api/dashboard":
            with db() as con:
                cnt = {s: 0 for s in L.STATUSES}
                for r in con.execute("SELECT status, COUNT(*) c FROM reports GROUP BY status"):
                    cnt[r["status"]] = r["c"]
                today = con.execute("SELECT COUNT(*) FROM reports WHERE created_at=?",
                                    (today_th().isoformat(),)).fetchone()[0]
                open_rows = con.execute("SELECT incident_code, severity FROM reports WHERE status IN (1,2,3,4)").fetchall()
                sev = {"EF": 0, "GHI": 0, "345": 0}
                charts = {}
                for r in open_rows:
                    s = r["severity"]
                    if s in "EF":
                        sev["EF"] += 1
                    elif s in "GHI":
                        sev["GHI"] += 1
                    elif s in "345":
                        sev["345"] += 1
                    g = L.chart_group(r["incident_code"])
                    charts.setdefault(g, {})
                    charts[g][s] = charts[g].get(s, 0) + 1
                mine = con.execute("SELECT COUNT(*) FROM reports WHERE user_id=?", (u["id"],)).fetchone()[0]
                overdue = {s: 0 for s in (1, 2, 4)}
                for r in con.execute("SELECT status, COUNT(*) c FROM reports WHERE created_at<? GROUP BY status",
                                     (overdue_before(),)):
                    if r["status"] in overdue:
                        overdue[r["status"]] = r["c"]
            return self.send_json({"status": cnt, "today": today, "severe": sev, "charts": charts, "mine": mine,
                                   "overdue": overdue})
        if path == "/api/reports":
            sql, args = "SELECT * FROM reports WHERE 1=1", []
            kw = (q.get("q") or [""])[0].strip()
            if kw:
                like = f"%{kw}%"
                codes = [c for c, n in L.all_incidents() if kw.lower() in (c + " " + n).lower()]
                sql += " AND (report_no LIKE ? OR detail LIKE ? OR incident_code LIKE ? OR sub_incident LIKE ?"
                args += [like, like, like, like]
                if codes:
                    sql += " OR incident_code IN (%s)" % ",".join("?" * len(codes))
                    args += codes
                sql += ")"
            st = (q.get("status") or [""])[0]
            if st:
                sql += " AND status=?"
                args.append(int(st))
            if (q.get("mine") or [""])[0] == "1":
                sql += " AND user_id=?"
                args.append(u["id"])
            if (q.get("today") or [""])[0] == "1":
                sql += " AND created_at=?"
                args.append(today_th().isoformat())
            if (q.get("open") or [""])[0] == "1":
                sql += " AND status IN (1,2,3,4)"
            if (q.get("older") or [""])[0] == "1":
                sql += " AND created_at<?"
                args.append(overdue_before())
            level = (q.get("level") or [""])[0]
            if level:
                sql += " AND severity IN (%s)" % ",".join("?" * len(level))
                args += list(level)
            sql += " ORDER BY created_at DESC, id DESC LIMIT 300"
            with db() as con:
                rows = [report_dict(r) for r in con.execute(sql, args)]
            group = (q.get("group") or [""])[0]
            if group:
                rows = [r for r in rows if L.chart_group(r["incident_code"]) == group]
            return self.send_json({"rows": rows})
        m = re.fullmatch(r"/api/reports/(\d+)(/pdf)?", path)
        if m:
            with db() as con:
                r = con.execute("SELECT r.*, u.fullname reporter FROM reports r LEFT JOIN users u ON u.id=r.user_id"
                                " WHERE r.id=?", (int(m.group(1)),)).fetchone()
            if not r:
                return self.send_json({"error": "ไม่พบรายงาน"}, 404)
            if m.group(2):
                return self.send_pdf(report_dict(r))
            return self.send_json({"report": report_dict(r)})
        self.send_json({"error": "not found"}, 404)

    def post(self):
        path = urlparse(self.path).path
        d = self.body()
        if path == "/api/login":
            with db() as con:
                r = con.execute("SELECT * FROM users WHERE username=?", (str(d.get("username", "")).strip(),)).fetchone()
            if not r or not checkpw(str(d.get("password", "")), r["password"]):
                return self.send_json({"error": "User ID หรือ Password ไม่ถูกต้อง"}, 401)
            sid = secrets.token_hex(16)
            with db() as con:
                con.execute("DELETE FROM sessions WHERE expires<?", (now().isoformat(),))
                con.execute("INSERT INTO sessions(sid,user_id,expires) VALUES(?,?,?)",
                            (sid, r["id"], (now() + timedelta(hours=SESSION_HOURS)).isoformat()))
            secure = "; Secure" if ONLINE else ""
            return self.send_json({"ok": True}, cookie=f"sid={sid}; Path=/; HttpOnly; SameSite=Strict{secure}")
        if path == "/api/logout":
            c = SimpleCookie(self.headers.get("Cookie", ""))
            if "sid" in c:
                with db() as con:
                    con.execute("DELETE FROM sessions WHERE sid=?", (c["sid"].value,))
            return self.send_json({"ok": True}, cookie="sid=; Path=/; Max-Age=0")
        u = self.need_user()
        if not u:
            return
        if path == "/api/password":
            new = str(d.get("new", ""))
            with db() as con:
                r = con.execute("SELECT password FROM users WHERE id=?", (u["id"],)).fetchone()
                if not checkpw(str(d.get("old", "")), r["password"]):
                    return self.send_json({"error": "รหัสผ่านเดิมไม่ถูกต้อง"}, 400)
                if len(new) < 4:
                    return self.send_json({"error": "รหัสผ่านใหม่ต้องมีอย่างน้อย 4 ตัวอักษร"}, 400)
                if new != d.get("confirm"):
                    return self.send_json({"error": "ยืนยันรหัสผ่านใหม่ไม่ตรงกัน"}, 400)
                con.execute("UPDATE users SET password=? WHERE id=?", (hpw(new), u["id"]))
            return self.send_json({"ok": True})
        if path == "/api/reports":
            errs = validate(d)
            if errs:
                return self.send_json({"error": "กรุณาตรวจสอบข้อมูลให้ครบถ้วนและถูกต้อง", "fields": errs}, 400)
            with db() as con:
                con.lock()
                no = next_no(con)
                vals = [d.get(k) or None for k in FIELDS]
                age = str(d.get("age_year") or "")
                vals[FIELDS.index("age_year")] = int(age) if age.isdigit() and len(age) < 4 else None
                con.execute(f"INSERT INTO reports(report_no,created_at,user_id,{','.join(FIELDS)}) "
                            f"VALUES(?,?,?,{','.join('?' * len(FIELDS))})",
                            [no, today_th().isoformat(), u["id"]] + vals)
            return self.send_json({"ok": True, "report_no": no})
        m = re.fullmatch(r"/api/reports/(\d+)/status", path)
        if m:
            if u["role"] != "admin":
                return self.send_json({"error": "เฉพาะผู้สอนเท่านั้น"}, 403)
            st = int(d.get("status", 0))
            if st not in L.STATUSES:
                return self.send_json({"error": "สถานะไม่ถูกต้อง"}, 400)
            with db() as con:
                con.execute("UPDATE reports SET status=? WHERE id=?", (st, int(m.group(1))))
            return self.send_json({"ok": True})
        if path == "/api/reset":
            if u["role"] != "admin":
                return self.send_json({"error": "เฉพาะผู้สอนเท่านั้น"}, 403)
            with db() as con:
                con.execute("DELETE FROM reports")
                seed_reports(con)
            return self.send_json({"ok": True})
        self.send_json({"error": "not found"}, 404)

    def static(self, path):
        if path in ("/", ""):
            path = "/index.html"
        fp = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not fp.startswith(STATIC) or not os.path.isfile(fp):
            fp = os.path.join(STATIC, "index.html")
        ext = os.path.splitext(fp)[1]
        ctype = {".html": "text/html", ".js": "text/javascript", ".css": "text/css",
                 ".svg": "image/svg+xml", ".png": "image/png", ".ttf": "font/ttf"}.get(ext, "application/octet-stream")
        with open(fp, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    init_db(reset="--reset" in sys.argv)
    print(f"ระบบจำลอง HRMS (ฝึกอบรม) เปิดที่ http://localhost:{PORT}")
    print("ฐานข้อมูล: " + ("Postgres (ออนไลน์)" if database.PG_URL else "SQLite ในเครื่อง"))
    print("ใช้ในห้องอบรมผ่าน LAN: ตั้ง HOST=0.0.0.0 ก่อนรัน   ปิดด้วย Ctrl+C")
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
