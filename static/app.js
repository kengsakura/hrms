/* ระบบจำลอง HRMS สำหรับฝึกอบรม: หน้าเว็บแบบหน้าเดียว (hash routing) */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let LK = null, ME = null;

async function api(path, data) {
  const opt = data === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/api/login") { ME = null; location.hash = "#/login"; }
  return { ok: r.ok, status: r.status, ...j };
}

const thDate = iso => { if (!iso) return ""; const [y, m, d] = iso.split("-"); return `${d}/${m}/${y}`; };
const todayISO = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };

/* ---------------- modal / tooltip ---------------- */
function modal(html, left) {
  const box = $("#modal-box");
  box.className = "modal-box" + (left ? " left" : "");
  box.innerHTML = html; $("#modal").classList.remove("hidden");
  return box;
}
function closeModal() { $("#modal").classList.add("hidden"); }
function confirmBox(text) {
  return new Promise(res => {
    const b = modal(`<div class="warn">?</div><div style="font-size:18px;margin-bottom:16px">${esc(text)}</div>
      <button class="btn" id="y">ตกลง</button> <button class="btn gray" id="n">ยกเลิก</button>`);
    $("#y", b).onclick = () => { closeModal(); res(true); };
    $("#n", b).onclick = () => { closeModal(); res(false); };
  });
}
document.addEventListener("click", e => {
  const i = e.target.closest(".info-i");
  const tip = $("#tip");
  if (i) {
    tip.textContent = LK.help[i.dataset.k] || "";
    const r = i.getBoundingClientRect();
    tip.style.left = (r.left + window.scrollX) + "px"; tip.style.top = (r.bottom + window.scrollY + 6) + "px";
    tip.classList.remove("hidden"); e.stopPropagation(); return;
  }
  tip.classList.add("hidden");
  if (!e.target.closest(".mi")) document.querySelectorAll(".mi.open").forEach(m => m.classList.remove("open"));
  if (!e.target.closest(".cb")) document.querySelectorAll(".cb-pop").forEach(p => p.remove());
});
const I = k => `<i class="info-i" data-k="${k}" title="คำอธิบายช่องนี้">i</i>`;

/* ---------------- combobox ที่พิมพ์ค้นหาได้ (คล้ายในระบบจริง) ---------------- */
function combo(host, { options = [], placeholder = "-เลือก-", width = "300px", search = true, onChange } = {}) {
  host.className = "cb"; host.style.width = width;
  host.innerHTML = `<div class="cb-disp ph" tabindex="0"></div>`;
  const disp = $(".cb-disp", host);
  const st = { value: "", options, disabled: false };
  const render = () => {
    const o = st.options.find(x => x.value === st.value);
    disp.textContent = o ? o.label : placeholder;
    disp.classList.toggle("ph", !o);
    host.classList.toggle("dis", st.disabled);
  };
  const open = () => {
    if (st.disabled) return;
    document.querySelectorAll(".cb-pop").forEach(p => p.remove());
    const pop = document.createElement("div");
    pop.className = "cb-pop";
    pop.innerHTML = (search ? `<input type="text" placeholder="พิมพ์เพื่อค้นหา">` : "") + `<div class="cb-list"></div>`;
    host.appendChild(pop);
    const list = $(".cb-list", pop), inp = $("input", pop);
    const draw = q => {
      q = (q || "").toLowerCase();
      let html = `<div class="cb-opt" data-v="">${esc(placeholder)}</div>`, lastG = null;
      st.options.filter(o => !q || o.label.toLowerCase().includes(q)).forEach(o => {
        if (o.group && o.group !== lastG) { html += `<div class="cb-opt grp">${esc(o.group)}</div>`; lastG = o.group; }
        html += `<div class="cb-opt${o.value === st.value ? " act" : ""}" data-v="${esc(o.value)}">${esc(o.label)}</div>`;
      });
      list.innerHTML = html;
    };
    draw("");
    if (inp) { inp.oninput = () => draw(inp.value); inp.focus(); }
    list.onclick = e => {
      const el = e.target.closest(".cb-opt"); if (!el || el.classList.contains("grp")) return;
      api_set(el.dataset.v, true); pop.remove();
    };
  };
  const api_set = (v, fire) => { st.value = v; render(); host.classList.remove("is-err"); if (fire && onChange) onChange(v); };
  disp.onclick = e => { e.stopPropagation(); if ($(".cb-pop", host)) $(".cb-pop", host).remove(); else open(); };
  disp.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } };
  render();
  return {
    get value() { return st.value; },
    set: v => api_set(v, false),
    setOptions: (opts, keep) => { st.options = opts; if (!keep || !opts.some(o => o.value === st.value)) st.value = ""; render(); },
    disable: d => { st.disabled = d; render(); },
    el: host,
  };
}
const opts = arr => arr.map(x => ({ value: x, label: x }));

/* ---------------- layout ---------------- */
function shell(active, inner) {
  $("#app").innerHTML = `
  <div class="nav">
    <div class="ver">HRMS Version 6.0 (จำลอง) · ${thDate(todayISO())}</div>
    <div class="bar">
      <span class="brand"><span class="logo sm">HRMS</span>${esc(LK.hospital.replace(" (ระบบจำลอง)", ""))}</span>
      <span class="mi ${active === "home" ? "on" : ""}" data-go="#/home">หน้าหลัก</span>
      <span class="mi ${active === "new" || active === "track" ? "on" : ""}">บันทึกข้อมูล ▾
        <div class="dd"><div data-go="#/new">บันทึกรายงานอุบัติการณ์ความเสี่ยง</div>
          <div data-go="#/track">ติดตาม/ค้นหารายงาน</div></div></span>
      ${["ฐานข้อมูล ▾", "บัญชีอุบัติการณ์ ▾", "รายงาน ▾", "RM Knowledge", "สิทธิ์การใช้งานระบบ ▾", "เข้าสู่เว็บไซต์ระบบ NRLS"]
        .map(t => `<span class="mi off" title="ระบบจำลองไม่ได้ทำเมนูนี้">${t}</span>`).join("")}
      <span class="sp"></span>
      <span class="mi">${esc(ME.fullname)}${ME.role === "admin" ? " (ผู้สอน)" : ""} ▾
        <div class="dd right">
          <div style="cursor:default;color:#777;font-size:13px">${esc(ME.unit)}</div>
          <div data-go="#/password">เปลี่ยนรหัสผ่าน</div>
          ${ME.role === "admin" ? `<div id="resetdb">ล้างข้อมูลรายงานทั้งหมด (ผู้สอน)</div>` : ""}
          <div id="logout">ออกจากระบบ</div>
        </div></span>
    </div>
  </div>
  <div class="page">${inner}</div>
  <footer>ระบบจำลองเพื่อการฝึกอบรม จัดทำเลียนแบบหน้าจอเพื่อการสอนเท่านั้น ไม่ได้เชื่อมต่อกับระบบ HRMS / NRLS จริง</footer>`;
  document.querySelectorAll(".nav .mi").forEach(m => m.addEventListener("click", e => {
    const go = e.target.closest("[data-go]");
    if (go) { location.hash = go.dataset.go; return; }
    if ($(".dd", m)) { const was = m.classList.contains("open"); document.querySelectorAll(".mi.open").forEach(x => x.classList.remove("open")); if (!was) m.classList.add("open"); e.stopPropagation(); }
  }));
  $("#logout").onclick = async () => { await api("/api/logout", {}); ME = null; location.hash = "#/login"; };
  const rs = $("#resetdb");
  if (rs) rs.onclick = async () => { if (await confirmBox("ล้างรายงานทั้งหมดแล้วใส่ข้อมูลตัวอย่างใหม่?")) { await api("/api/reset", {}); route(); } };
}

function showSeverity(kind) {
  const row = l => `<tr><td>${esc(l[0])}</td><td>${esc(l[1])}</td></tr>`;
  const band = k => "ABCDEFGHI".indexOf(k) < 2 ? "b1" : "CD".includes(k) ? "b2" : "EF".includes(k) ? "b3" : "b4";
  const clinical = `<div class="sevhead"><div>— อุบัติการณ์ทางคลินิก</div><b>ระดับความรุนแรง</b><div>แบ่งเป็น 9 ระดับ (A–I)</div></div>
    <table class="sevc"><thead><tr><th>ระดับ</th><th>ลักษณะการเกิดอุบัติการณ์</th><th>ผลกระทบ</th><th>การจัดกลุ่ม</th></tr></thead>
    <tbody>${LK.clinical_table.map(([k, type, risk, effect, group]) => `<tr class="${band(k)}"><td>${k}</td>
      <td><b>${type}</b>${risk ? `<br><em>(${risk})</em>` : ""}</td><td>${esc(effect)}</td><td>${esc(group)}</td></tr>`).join("")}</tbody></table>`;
  const b = modal(`${kind !== "G" ? clinical : ""}
    ${kind !== "C" ? `<h3>ด้านทั่วไป (1-5)</h3><table class="sev">${LK.general.map(row).join("")}</table>
    <p class="small">มูลค่าความเสียหายของระดับ 1-5 เป็นตัวอย่าง ควรใช้เกณฑ์ของคณะกรรมการความเสี่ยงของโรงพยาบาล</p>` : ""}
    <div style="text-align:center;margin-top:12px"><button class="btn" id="x">ปิด</button></div>`, true);
  $("#x", b).onclick = closeModal;
}

/* ---------------- หน้า login ---------------- */
function pageLogin() {
  $("#app").innerHTML = `
  <div class="lg-head"><span class="logo">HRMS</span>
    <div class="lg-title"><b>ระบบสารสนเทศการบริหารจัดการความเสี่ยงของสถานพยาบาล (จำลอง)</b><div>Healthcare Risk Management System</div></div></div>
  <div class="lg-wrap">
    <div class="lg-panel"><div class="hd"><span class="key">🔑</span>Healthcare Risk Management System</div>
      <form class="bd" id="f" autocomplete="off">
        <div class="lg-row"><label>User ID</label><input type="text" id="u" placeholder="Username"></div>
        <div class="lg-row"><label>Password</label><input type="password" id="p" placeholder="Password">
          <button type="button" class="btn gray sm" id="eye" title="แสดง/ซ่อนรหัสผ่าน">👁</button></div>
        <div class="lg-row"><label></label><button class="btn sm">Log in</button>
          <button type="button" class="btn org sm" id="forgot">Forgot Password</button></div>
        <div class="err" id="e"></div>
      </form></div>
    <div class="lg-side"><h2>${esc(LK.hospital)}</h2><span class="badge-v">Version 6.0 (จำลอง)</span>
      <div class="lg-hint">บัญชีสำหรับฝึก ขอรับจากผู้สอน<br>ห้ามใช้ User ID หรือรหัสผ่านของระบบจริง</div></div>
  </div>
  <footer>ระบบจำลองเพื่อการฝึกอบรม ไม่ใช่ระบบจริง</footer>`;
  $("#eye").onclick = () => { const p = $("#p"); p.type = p.type === "password" ? "text" : "password"; };
  $("#forgot").onclick = () => { const b = modal(`<div class="warn">!</div><p>ในระบบจริง ให้ติดต่อผู้ดูแลระบบของโรงพยาบาลเพื่อขอรหัสผ่านใหม่</p><button class="btn" id="x">ตกลง</button>`); $("#x", b).onclick = closeModal; };
  $("#f").onsubmit = async e => {
    e.preventDefault();
    const r = await api("/api/login", { username: $("#u").value, password: $("#p").value });
    if (!r.ok) { $("#e").textContent = r.error; return; }
    ME = (await api("/api/me")).user; location.hash = "#/home";
  };
  $("#u").focus();
}

/* ---------------- หน้าหลัก ---------------- */
const COLORS = { A: "#00bcd4", B: "#14c3a2", C: "#16c060", D: "#8bd81f", E: "#c9e21b", F: "#f2c418", G: "#f39a1e", H: "#ee6a2b", I: "#d9342b",
  1: "#14c3a2", 2: "#8bd81f", 3: "#f2c418", 4: "#ee6a2b", 5: "#d9342b" };
function donut(data, group) {
  const go = k => `data-f="open=1&amp;group=${encodeURIComponent(group)}&amp;level=${k}"`;
  const keys = Object.keys(data).sort(), total = keys.reduce((s, k) => s + data[k], 0);
  if (!total) return `<div class="empty">ไม่มีรายงานที่อยู่ระหว่างการแก้ไข</div>`;
  let a = -Math.PI / 2, paths = "", labels = "";
  const R = 90, r = 50, cx = 110, cy = 110;
  keys.forEach(k => {
    const v = data[k], ang = v / total * Math.PI * 2, a2 = a + ang;
    const p = (rad, t) => [cx + rad * Math.cos(t), cy + rad * Math.sin(t)];
    const large = ang > Math.PI ? 1 : 0;
    const [x1, y1] = p(R, a), [x2, y2] = p(R, a2 - 1e-4), [x3, y3] = p(r, a2 - 1e-4), [x4, y4] = p(r, a);
    paths += `<path ${go(k)} d="M${x1},${y1} A${R},${R} 0 ${large} 1 ${x2},${y2} L${x3},${y3} A${r},${r} 0 ${large} 0 ${x4},${y4}Z" fill="${COLORS[k] || "#999"}" stroke="#fff" stroke-width="1.5"/>`;
    const [lx, ly] = p((R + r) / 2, a + ang / 2);
    labels += `<text ${go(k)} x="${lx}" y="${ly - 2}" text-anchor="middle" font-size="11" fill="#fff">${v}</text><text ${go(k)} x="${lx}" y="${ly + 11}" text-anchor="middle" font-size="10" fill="#fff">${Math.round(v / total * 100)}%</text>`;
    a = a2;
  });
  return `<div class="legend">${keys.map(k => `<span ${go(k)}><i style="background:${COLORS[k]}"></i>${k}</span>`).join("")}</div>
    <svg viewBox="0 0 220 220" width="220" height="220" style="display:block;margin:auto">${paths}${labels}</svg>`;
}
async function pageHome() {
  const d = await api("/api/dashboard");
  if (!d.ok) return;
  const s = d.status;
  const row = (txt, n, cls, q) => `<div class="cnt-row" data-f="${q}"><span>${txt}</span><span class="pill ${cls}">${n}</span></div>`;
  shell("home", `
  <div class="grid2">
    <div>
      <div class="panel"><div class="ph">รายงานอุบัติการณ์ความเสี่ยง</div><div class="pb" style="text-align:center">
        <button class="btn" onclick="location.hash='#/new'">บันทึกรายงานอุบัติการณ์ความเสี่ยง</button>
        <button class="btn org" onclick="location.hash='#/track'">ติดตาม เฝ้าระวังอุบัติการณ์ความเสี่ยง</button>
        <form id="sf" style="margin-top:12px"><input type="text" id="kw" class="w100p" placeholder="ระบุ Keyword ในการค้นหาเช่น รหัสรายงาน รหัสอุบัติการ หรือชื่ออุบัติการบางส่วน"><br>
        <button class="btn sm" style="margin-top:8px">🔍 ค้นหา</button></form></div></div>
      <div class="panel green"><div class="ph">ติดตามและเฝ้าระวังรายงานอุบัติการณ์ความเสี่ยง</div><div class="pb">
        ${row("วันนี้มีรายงานอุบัติการณ์ความเสี่ยงใหม่", d.today, "", "today=1")}
        ${row("อุบัติการณ์ความเสี่ยง รอยืนยัน", s[1], "blue", "status=1")}
        ${row(LK.statuses[2], s[2], "green", "status=2")}
        ${row(LK.statuses[3], s[3], "yellow", "status=3")}
        ${row(LK.statuses[4], s[4], "red", "status=4")}
        <hr class="sep">
        ${row("รายงานที่อยู่ในสถานะ รอยืนยัน นานมากกว่า 30 วัน", d.overdue[1], "red", "status=1&older=1")}
        ${row("รายงานที่อยู่ในสถานะ รอแก้ไข นานมากกว่า 30 วัน", d.overdue[2], "red", "status=2&older=1")}
        ${row("รายงานที่อยู่ในสถานะ อยู่ระหว่างดำเนินการของกรรมการความเสี่ยง นานมากกว่า 30 วัน", d.overdue[4], "red", "status=4&older=1")}
      </div></div>
      <div class="panel orange"><div class="ph">เฝ้าระวังอุบัติการณ์ความเสี่ยงรุนแรง</div><div class="pb">
        ${row("อุบัติการณ์ความเสี่ยงระดับ E,F", d.severe.EF, "yellow", "level=EF&open=1")}
        ${row("อุบัติการณ์ความเสี่ยงระดับ G,H,I", d.severe.GHI, "red", "level=GHI&open=1")}
        ${row("อุบัติการณ์ความเสี่ยงระดับ 3,4,5", d.severe["345"], "red", "level=345&open=1")}
      </div></div>
    </div>
    <div><div class="panel red"><div class="ph">สถิติการเกิดอุบัติการณ์ความเสี่ยงที่อยู่ระหว่างการแก้ไข</div><div class="pb"><div class="charts">
      ${LK.groups.map(g => `<div class="panel"><div class="ph link" data-f="open=1&group=${encodeURIComponent(g)}">${esc(g)} ›</div><div class="pb">${donut(d.charts[g] || {}, g)}</div></div>`).join("")}
    </div></div></div></div>
  </div>`);
  $("#sf").onsubmit = e => { e.preventDefault(); location.hash = "#/track?q=" + encodeURIComponent($("#kw").value); };
  document.querySelectorAll("[data-f]").forEach(r => r.onclick = () => location.hash = "#/track?" + r.getAttribute("data-f"));
}

/* ---------------- หน้าบันทึกรายงาน ---------------- */
function pageNew() {
  const L = (txt, req, k) => `<label>${txt}${req ? `<span class="req">${req}</span>` : ""} :${k ? I(k) : ""}</label>`;
  const fileRow = id => `<div class="file"><span class="lb">เอกสารประกอบ :</span><input type="file" id="${id}" multiple></div>`;
  shell("new", `
  <div class="panel"><div class="ph" style="font-size:17px">บันทึกรายงานอุบัติการณ์ความเสี่ยง</div><div class="pb">
  <div class="notice">* หมายถึง ข้อมูลที่บังคับกรอก<br>** หมายถึง ข้อมูลตาม Standard Data Set &amp; Terminologies ที่ต้องส่งเข้าสู่ระบบ NRLS<br>
  [การแนบเอกสารประกอบสามารถแนบได้มากกว่า 1 ไฟล์ในแต่ละหัวข้อ แต่ขนาดของไฟล์รวมทั้งหมดต้องไม่เกิน 10 MB ในแต่ละขั้นตอนตั้งแต่การรายงาน ยืนยัน แก้ไขระดับหัวหน้า จนถึงการแก้ไขในระดับกรรมการ]
  <br><span class="small">(ระบบจำลอง: เก็บเฉพาะชื่อไฟล์ ไม่อัปโหลดไฟล์จริง)</span></div>
  <form id="f" autocomplete="off">
  <div class="frow">${L("วันที่บันทึกรายงานอุบัติการณ์", "", "created")}<div class="fctl"><input type="text" readonly value="📅 ${thDate(todayISO())}" style="width:200px"></div></div>
  <div class="frow">${L("หน่วยงานที่ค้นพบ/บันทึกรายงานอุบัติการณ์", "*", "unit")}<div class="fctl"><div id="unit"></div></div></div>
  <div class="frow">${L("ประเภทสถานที่", "**", "place_type")}<div class="fctl"><div id="place_type"></div></div></div>
  <div class="frow">${L("สถานที่เกิดเหตุ", "*", "place")}<div class="fctl"><div id="place"></div></div></div>
  <div class="frow">${L("รายละเอียดการเกิดเหตุ", "*", "detail")}<div class="fctl"><span class="hint">กรณีเป็นความเสี่ยงด้านยา ให้ระบุชื่อยาที่เกิดปัญหาด้วย</span>
    <textarea id="detail" class="w100p" placeholder="กรณีเป็นความเสี่ยงด้านยา ให้ระบุชื่อยาที่เกิดปัญหาด้วย"></textarea>${fileRow("detail_file")}</div></div>
  <div class="frow">${L("เป็นอุบัติการณ์เรื่องใด", "**", "incident_code")}<div class="fctl"><div id="incident_code"></div>
    <button type="button" class="btn info sm" id="incinfo" style="width:180px">ดูรายละเอียด</button></div></div>
  <div class="frow">${L("เป็นอุบัติการณ์เรื่องย่อยภายใน รพ. เรื่องใด", "", "sub_incident")}<div class="fctl"><div id="sub_incident"></div></div></div>
  <div class="frow">${L("ระดับความรุนแรง", "**", "severity")}<div class="fctl"><div id="severity"></div>
    <button type="button" class="btn info sm" id="sevinfo">ดูรายละเอียด</button></div></div>
  <div class="frow">${L("ผู้ได้รับผลกระทบ", "**", "affected")}<div class="fctl"><div id="affected"></div>
    <span class="inline-lbl person">เพศ <span class="req">**</span> :</span><div id="sex" class="person"></div></div></div>
  <div class="frow person">${L("อายุ", "**", "age")}<div class="fctl"><div id="age_type"></div>
    <input type="number" id="age_year" min="1" max="130" style="width:90px">
    <span class="small">ปี (เศษของปีน้อยกว่า 6 เดือนให้นับเป็น 0 ปี ตั้งแต่ 6 เดือนขึ้นไปนับเป็น 1 ปี)</span></div></div>
  <div class="frow">${L("วันที่เกิดอุบัติการณ์", "**", "occurred_date")}<div class="fctl"><input type="date" id="occurred_date" max="${todayISO()}">
    <span class="inline-lbl">วันที่ค้นพบว่าเกิดอุบัติการณ์<span class="req">*</span> :${I("found_date")}</span><input type="date" id="found_date" max="${todayISO()}"></div></div>
  <div class="frow">${L("ช่วงเวลาที่เกิดอุบัติการณ์ ** เวร", "", "shift")}<div class="fctl"><div id="shift"></div>
    <span class="inline-lbl">หรือ เวลา :</span><select id="hh"><option value=""></option>${[...Array(24).keys()].map(h => `<option>${String(h).padStart(2, "0")}</option>`).join("")}</select> :
    <select id="mm"><option value=""></option>${[...Array(60).keys()].map(m => `<option>${String(m).padStart(2, "0")}</option>`).join("")}</select>
    <span class="small">เช่น 21:59</span></div></div>
  <div class="frow">${L("แหล่งที่มา/วิธีการค้นพบอุบัติการณ์", "*", "source")}<div class="fctl"><div id="source"></div></div></div>
  <div class="frow">${L("การจัดการเบื้องต้น", "*", "action")}<div class="fctl"><textarea id="action" class="w100p" style="min-height:150px"></textarea>${fileRow("action_file")}</div></div>
  <div class="actions"><button class="btn">💾 บันทึก</button><button type="button" class="btn gray" id="cancel">✖ ยกเลิก</button></div>
  </form></div></div>`);

  const C = {};
  C.unit = combo($("#unit"), { options: opts(LK.units), width: "390px" });
  C.unit.set(ME.unit);
  C.place_type = combo($("#place_type"), { options: opts(LK.place_types), width: "290px", search: false,
    onChange: v => { C.place.setOptions(placeOpts(v)); } });
  const placeOpts = t => (LK.places[t] || []).flatMap(([g, list]) => list.map(p => ({ value: p, label: p, group: g })));
  C.place = combo($("#place"), { options: [], width: "290px" });
  C.incident_code = combo($("#incident_code"), { width: "680px",
    options: LK.incidents.map(x => ({ value: x.code, label: `${x.code} : ${x.name}`, group: `${x.code.slice(0, 3)} · ${LK.incident_types[x.code.slice(0, 3)]} (${x.kind === "C" ? "ด้านคลินิก" : "ด้านทั่วไป"})` })),
    onChange: v => {
      C.sub_incident.setOptions(opts(LK.sub_incidents[v] || []));
      C.sub_incident.disable(!(LK.sub_incidents[v] || []).length);
      const inc = LK.incidents.find(x => x.code === v);
      C.severity.setOptions(inc ? sevOpts(inc.kind) : []);
    } });
  C.sub_incident = combo($("#sub_incident"), { options: [], width: "680px" });
  C.sub_incident.disable(true);
  const sevOpts = kind => (kind === "C" ? LK.clinical : LK.general).map(([k, t]) => ({ value: k, label: `${k} ${t}` }));
  C.severity = combo($("#severity"), { options: [], width: "490px", search: false, placeholder: "-เลือก- (เลือกอุบัติการณ์ก่อน)" });
  C.affected = combo($("#affected"), { options: opts(LK.affected), width: "290px", search: false, onChange: () => togglePerson() });
  C.sex = combo($("#sex"), { options: opts(LK.sex), width: "170px", search: false, placeholder: "เลือก" });
  C.age_type = combo($("#age_type"), { options: opts(LK.age_types), width: "330px", search: false,
    onChange: v => { const y = $("#age_year"); y.disabled = v !== "อายุตั้งแต่ 1 ปีขึ้นไป"; if (y.disabled) y.value = ""; } });
  C.shift = combo($("#shift"), { options: opts(LK.shifts), width: "390px", search: false });
  C.source = combo($("#source"), { options: opts(LK.sources), width: "390px" });
  const togglePerson = () => document.querySelectorAll(".person").forEach(el => el.style.display = C.affected.value === "รายบุคคล" ? "" : "none");
  togglePerson();

  $("#incinfo").onclick = () => {
    const inc = LK.incidents.find(x => x.code === C.incident_code.value);
    const b = modal(inc ? `<h3 style="margin-top:0">${esc(inc.code)}</h3><p>${esc(inc.name)}</p>
      <p class="small">ประเภท: ${inc.kind === "C" ? "ความเสี่ยงด้านคลินิก (ใช้ระดับ A-I)" : "ความเสี่ยงด้านทั่วไป (ใช้ระดับ 1-5)"}<br>กลุ่ม: ${esc(inc.group)}</p>
      <p class="small">อักษรตัวแรกของรหัส: C = Clinical (คลินิก), G = General (ทั่วไป)</p>`
      : `<div class="warn">!</div><p>กรุณาเลือก "เป็นอุบัติการณ์เรื่องใด" ก่อน</p>`, !!inc);
    b.insertAdjacentHTML("beforeend", `<div style="text-align:center"><button class="btn" id="x">ปิด</button></div>`);
    $("#x", b).onclick = closeModal;
  };
  $("#sevinfo").onclick = () => { const inc = LK.incidents.find(x => x.code === C.incident_code.value); showSeverity(inc && inc.kind); };
  $("#cancel").onclick = async () => { if (await confirmBox("ยกเลิกการบันทึกและกลับหน้าหลัก?")) location.hash = "#/home"; };

  $("#f").onsubmit = async e => {
    e.preventDefault();
    const fn = id => [...$("#" + id).files].map(f => f.name).join(", ");
    const hh = $("#hh").value, mm = $("#mm").value;
    const data = {
      unit: C.unit.value, place_type: C.place_type.value, place: C.place.value, detail: $("#detail").value.trim(),
      detail_file: fn("detail_file"), incident_code: C.incident_code.value, sub_incident: C.sub_incident.value,
      severity: C.severity.value, affected: C.affected.value,
      sex: C.affected.value === "รายบุคคล" ? C.sex.value : "", age_type: C.affected.value === "รายบุคคล" ? C.age_type.value : "",
      age_year: C.affected.value === "รายบุคคล" ? $("#age_year").value : "",
      occurred_date: $("#occurred_date").value, found_date: $("#found_date").value, shift: C.shift.value,
      occurred_time: hh && mm ? `${hh}:${mm}` : "", source: C.source.value, action: $("#action").value.trim(), action_file: fn("action_file"),
    };
    document.querySelectorAll(".is-err").forEach(x => x.classList.remove("is-err"));
    document.querySelectorAll(".fctl .msg").forEach(x => x.remove());
    if (!(await confirmBox("ยืนยันการบันทึกข้อมูล ?"))) return;
    const r = await api("/api/reports", data);
    if (!r.ok) {
      const f = r.fields || {};
      Object.entries(f).forEach(([k, msg]) => {
        const el = C[k] ? C[k].el : $("#" + k);
        if (!el) return;
        el.classList.add("is-err");
        el.closest(".fctl").insertAdjacentHTML("beforeend", `<div class="msg">${esc(msg)}</div>`);
      });
      const b = modal(`<div class="warn">!</div><p style="font-size:17px">${esc(r.error)}</p>
        <div class="small" style="text-align:left;margin:0 auto 14px;max-width:420px">${Object.values(f).map(m => "• " + esc(m)).join("<br>")}</div>
        <button class="btn" id="x">ตกลง</button>`);
      $("#x", b).onclick = () => { closeModal(); const first = document.querySelector(".is-err"); if (first) first.scrollIntoView({ block: "center" }); };
      return;
    }
    const b = modal(`<div class="check">✓</div><div class="bigno">${esc(r.report_no)}</div><p>บันทึกข้อมูลเรียบร้อยแล้ว</p><button class="btn" id="x">OK</button>`);
    $("#x", b).onclick = () => { closeModal(); location.hash = "#/home"; };
  };
}

/* ---------------- หน้าติดตาม/ค้นหา ---------------- */
async function pageTrack(params) {
  const q = params.get("q") || "", st = params.get("status") || "", mine = params.get("mine") === "1";
  const extra = new URLSearchParams(), tags = [];
  ["today", "open", "level", "group", "older"].forEach(k => { if (params.get(k)) extra.set(k, params.get(k)); });
  if (extra.get("today")) tags.push("บันทึกวันนี้");
  if (extra.get("group")) tags.push(extra.get("group"));
  if (extra.get("level")) tags.push("ระดับ " + [...extra.get("level")].join(","));
  if (extra.get("open")) tags.push("อยู่ระหว่างการแก้ไข");
  if (extra.get("older")) tags.push(LK.statuses[st] + " นานมากกว่า 30 วัน");
  const r = await api(`/api/reports?q=${encodeURIComponent(q)}&status=${st}&mine=${mine ? 1 : ""}&${extra}`);
  if (!r.ok) return;
  shell("track", `
  <div class="panel orange"><div class="ph">ติดตาม เฝ้าระวังอุบัติการณ์ความเสี่ยง</div><div class="pb">
    <form class="filters" id="ff">
      <input type="text" id="q" value="${esc(q)}" placeholder="รหัสรายงาน รหัสอุบัติการณ์ หรือคำค้น" style="width:320px">
      <select id="st"><option value="">ทุกสถานะ</option>${Object.entries(LK.statuses).map(([k, v]) => `<option value="${k}" ${k === st ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
      <label><input type="checkbox" id="mine" ${mine ? "checked" : ""}> เฉพาะรายงานที่ฉันบันทึก</label>
      <button class="btn sm">🔍 ค้นหา</button> <span class="small">พบ ${r.rows.length} รายการ</span>
    </form>
    ${tags.length ? `<p class="small">กรองจากหน้าหลัก: <b>${esc(tags.join(" · "))}</b> · <a href="#/track">ล้างตัวกรอง</a></p>` : ""}
    <table class="list"><thead><tr><th>เลขที่รายงาน</th><th>วันที่บันทึก</th><th>อุบัติการณ์</th><th>ระดับ</th><th>สถานที่เกิดเหตุ</th><th>สถานะ</th><th></th></tr></thead>
    <tbody>${r.rows.map(x => `<tr><td>${esc(x.report_no)}</td><td>${thDate(x.created_at)}</td>
      <td><b>${esc(x.incident_code)}</b> ${esc(x.incident_name)}${x.sub_incident ? `<div class="small">${esc(x.sub_incident)}</div>` : ""}</td>
      <td>${esc(x.severity)}</td><td>${esc(x.place)}</td><td><span class="st st${x.status}">${esc(x.status_name)}</span></td>
      <td><button class="btn sm" data-id="${x.id}">ดูรายละเอียด</button></td></tr>`).join("") || `<tr><td colspan="7" class="empty">ไม่พบรายงาน</td></tr>`}</tbody></table>
  </div></div>`);
  $("#ff").onsubmit = e => {
    e.preventDefault();
    const p = new URLSearchParams();
    if ($("#q").value) p.set("q", $("#q").value);
    if ($("#st").value) p.set("status", $("#st").value);
    if ($("#mine").checked) p.set("mine", "1");
    location.hash = "#/track?" + p.toString();
  };
  document.querySelectorAll("button[data-id]").forEach(b => b.onclick = () => location.hash = "#/report/" + b.dataset.id);
}

async function pageReport(id) {
  const r = await api("/api/reports/" + id);
  if (!r.ok) { shell("track", `<div class="empty">${esc(r.error || "ไม่พบรายงาน")}</div>`); return; }
  const x = r.report;
  const sevText = ([...LK.clinical, ...LK.general].find(l => l[0] === x.severity) || ["", ""])[1];
  const row = (k, v) => `<dt>${k}</dt><dd>${esc(v) || "-"}</dd>`;
  shell("track", `
  <div class="panel"><div class="ph">รายละเอียดรายงานอุบัติการณ์ความเสี่ยง เลขที่ ${esc(x.report_no)}</div><div class="pb">
    <p>สถานะ: <span class="st st${x.status}">${esc(x.status_name)}</span></p>
    <dl class="det">
      ${row("วันที่บันทึกรายงาน", thDate(x.created_at))}${row("ผู้บันทึก", x.reporter)}
      ${row("หน่วยงานที่ค้นพบ/บันทึก", x.unit)}${row("ประเภทสถานที่", x.place_type)}${row("สถานที่เกิดเหตุ", x.place)}
      ${row("รายละเอียดการเกิดเหตุ", x.detail)}${row("ไฟล์แนบ", x.detail_file)}
      ${row("เป็นอุบัติการณ์เรื่องใด", `${x.incident_code} : ${x.incident_name}`)}${row("อุบัติการณ์ย่อย", x.sub_incident)}
      ${row("ระดับความรุนแรง", `${x.severity} ${sevText}`)}${row("ผู้ได้รับผลกระทบ", x.affected)}
      ${x.affected === "รายบุคคล" ? row("เพศ / อายุ", `${x.sex || "-"} / ${x.age_type || "-"}${x.age_year ? " " + x.age_year + " ปี" : ""}`) : ""}
      ${row("วันที่เกิดอุบัติการณ์", thDate(x.occurred_date))}${row("วันที่ค้นพบ", thDate(x.found_date))}
      ${row("ช่วงเวลา (เวร) / เวลา", [x.shift, x.occurred_time].filter(Boolean).join(" / "))}
      ${row("แหล่งที่มา/วิธีการค้นพบ", x.source)}${row("การจัดการเบื้องต้น", x.action)}${row("ไฟล์แนบ", x.action_file)}
    </dl>
    ${ME.role === "admin" ? `<hr class="sep"><div class="filters"><b>ผู้สอน: จำลองการเปลี่ยนสถานะ</b>
      <select id="ns">${Object.entries(LK.statuses).map(([k, v]) => `<option value="${k}" ${+k === x.status ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>
      <button class="btn sm green" id="save">บันทึกสถานะ</button></div>` : ""}
    <div class="actions"><button class="btn gray" onclick="history.back()">ย้อนกลับ</button><button class="btn green" id="dl">⬇ ดาวน์โหลดไฟล์</button></div>
  </div></div>`);
  $("#dl").onclick = () => downloadReport(id, $("#dl"));
  const s = $("#save");
  if (s) s.onclick = async () => { await api(`/api/reports/${id}/status`, { status: +$("#ns").value }); route(); };
}

async function downloadReport(id, btn) {
  const label = btn.textContent;
  btn.disabled = true; btn.textContent = "กำลังสร้างไฟล์…";
  try {
    const res = await fetch(`/api/reports/${id}/pdf`);
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || "สร้างไฟล์ไม่สำเร็จ");
    const m = /filename\*=UTF-8''([^;]+)/.exec(res.headers.get("Content-Disposition") || "");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await res.blob());
    a.download = m ? decodeURIComponent(m[1]) : "report.pdf";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  } catch (err) {
    const b = modal(`<div class="warn">!</div><p>${esc(err.message)}</p><button class="btn" id="x">ตกลง</button>`);
    $("#x", b).onclick = closeModal;
  }
  btn.disabled = false; btn.textContent = label;
}

/* ---------------- เปลี่ยนรหัสผ่าน ---------------- */
function pagePassword() {
  shell("", `<div class="panel" style="max-width:620px;margin:auto"><div class="ph">เปลี่ยนรหัสผ่าน</div><div class="pb">
    <form id="f">
      <div class="frow" style="grid-template-columns:200px 1fr"><label>รหัสผ่านเดิม<span class="req">*</span> :</label><div class="fctl"><input type="password" id="o"></div></div>
      <div class="frow" style="grid-template-columns:200px 1fr"><label>รหัสผ่านใหม่<span class="req">*</span> :</label><div class="fctl"><input type="password" id="n"></div></div>
      <div class="frow" style="grid-template-columns:200px 1fr"><label>ยืนยันรหัสผ่านใหม่<span class="req">*</span> :</label><div class="fctl"><input type="password" id="c"></div></div>
      <div class="err" id="e" style="text-align:center"></div>
      <div class="actions"><button class="btn">💾 บันทึก</button></div>
    </form></div></div>`);
  $("#f").onsubmit = async e => {
    e.preventDefault();
    const r = await api("/api/password", { old: $("#o").value, new: $("#n").value, confirm: $("#c").value });
    if (!r.ok) { $("#e").textContent = r.error; return; }
    const b = modal(`<div class="check">✓</div><p>เปลี่ยนรหัสผ่านเรียบร้อยแล้ว</p><button class="btn" id="x">OK</button>`);
    $("#x", b).onclick = () => { closeModal(); location.hash = "#/home"; };
  };
}

/* ---------------- router ---------------- */
async function route() {
  closeModal();
  const [path, qs] = (location.hash.slice(1) || "/home").split("?");
  const params = new URLSearchParams(qs || "");
  if (!ME) ME = (await api("/api/me")).user;
  if (!ME) { if (path !== "/login") { location.hash = "#/login"; return; } return pageLogin(); }
  if (path === "/login") { location.hash = "#/home"; return; }
  window.scrollTo(0, 0);
  if (path === "/new") return pageNew();
  if (path === "/track") return pageTrack(params);
  if (path.startsWith("/report/")) return pageReport(path.split("/")[2]);
  if (path === "/password") return pagePassword();
  return pageHome();
}
(async () => { LK = await (await fetch("/api/lookups")).json(); window.addEventListener("hashchange", route); route(); })();
