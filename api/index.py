# -*- coding: utf-8 -*-
"""จุดเข้าของ Vercel: ทุกคำขอ /api/... วิ่งเข้าตัวจัดการเดียวกับ server.py"""
import os
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402


class handler(server.H):
    def parse_request(self):
        ok = super().parse_request()
        if ok:
            # vercel.json ส่งเส้นทางเดิมมาใน __path
            p = urlsplit(self.path)
            query = parse_qsl(p.query, keep_blank_values=True)
            sub = dict(query).get("__path")
            if sub is not None:
                rest = urlencode([(k, v) for k, v in query if k != "__path"])
                self.path = "/api/" + sub + ("?" + rest if rest else "")
        return ok
