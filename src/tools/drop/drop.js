"use strict";
const T = {
  ar: { join: "الاتصال بالكمبيوتر", pinHelp: "اكتب الرقم الظاهر على شاشة MoDocs.", connect: "اتصال", waitTitle: "اضغط «سماح» على الكمبيوتر", waitHelp: "ستظهر هنا الملفات بعد الموافقة.",
    send: "إرسال ملفات إلى الكمبيوتر", fromPc: "ملفات من الكمبيوتر", none: "لا توجد ملفات بعد.", get: "تنزيل", sent: "وصل كاملًا", wrong: "الرقم غير صحيح.", closed: "انتهت الجلسة. ابدأ غرفة جديدة من MoDocs.",
    retry: "انقطع الاتصال. نحاول المتابعة…", failed: "لم يكتمل الإرسال.", space: "مساحة الكمبيوتر لا تكفي.", bad: "الملف الذي وصل غير مطابق. حاول مرة أخرى.", again: "إعادة المحاولة" },
  en: { join: "Connect to your PC", pinHelp: "Type the number shown in MoDocs.", connect: "Connect", waitTitle: "Press “Allow” on the PC", waitHelp: "Files appear here after that.",
    send: "Send files to the PC", fromPc: "Files from the PC", none: "No files yet.", get: "Download", sent: "Arrived complete", wrong: "The number is not correct.", closed: "The session has ended. Start a new room in MoDocs.",
    retry: "Connection lost. Trying to continue…", failed: "The file was not sent.", space: "The PC does not have enough free space.", bad: "The downloaded file did not match. Try again.", again: "Try again" } };
let lang = (navigator.language || "ar").startsWith("ar") ? "ar" : "en", shown = "", paired = false;
const $ = (id) => document.getElementById(id), t = (k) => T[lang][k];
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
function words() {
  document.documentElement.lang = lang; document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  $("lang").textContent = lang === "ar" ? "English" : "العربية";
  document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = t(e.dataset.t); });
  shown = "";
}
$("lang").onclick = () => { lang = lang === "ar" ? "en" : "ar"; words(); if (paired) refresh(); };
const view = (name) => ["pair", "wait", "room"].forEach((n) => { $(n).hidden = n !== name; });
const note = (text) => { $("note").textContent = text || ""; };
const size = (n) => { const u = ["B", "KB", "MB", "GB"]; let i = 0; while (n >= 1024 && i < 3) { n /= 1024; i++; } return "\u2068" + n.toFixed(i && n < 100 ? 1 : 0) + " " + u[i] + "\u2069"; };
const hex = (b) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join("");
async function pair(proof) {
  note("");
  try {
    const r = await fetch("/pair", { method: "POST", body: JSON.stringify({ proof }) });
    if (!r.ok) { note(t("wrong")); return; }
    view("wait");
    for (;;) {
      const s = await fetch("/state");
      if (s.ok) break;
      if (s.status === 401) { view("pair"); return; }
      await wait(1000);
    }
    paired = true; view("room"); refresh();
  } catch { note(t("closed")); }
}
$("go").onclick = () => pair($("pin").value.trim().replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d)));
$("pin").onkeydown = (e) => { if (e.key === "Enter") $("go").click(); };
let missed = 0;
async function refresh() {
  try {
    const r = await fetch("/state");
    if (!r.ok) throw 0;
    const s = await r.json(), key = lang + JSON.stringify(s.files);
    note(""); missed = 0;
    if (key !== shown) { shown = key; list(s.files); }
  } catch { note(t(++missed < 6 ? "retry" : "closed")); }
}
setInterval(() => { if (paired && !document.hidden) refresh(); }, 3000);
function row(name, detail) {
  const e = document.createElement("div"); e.className = "item";
  const d = document.createElement("div"), b = document.createElement("strong"), s = document.createElement("small");
  const own = document.createElement("bdi"); own.textContent = name; b.append(own); s.textContent = detail; d.append(b, s); e.append(d);
  return { e, d, s };
}
function list(files) {
  const box = $("list"); box.textContent = "";
  if (!files.length) { box.textContent = t("none"); return; }
  for (const f of files) {
    const { e, d, s } = row(f.name, size(f.size)), b = document.createElement("button");
    b.type = "button"; b.textContent = t("get"); b.onclick = () => get(f, d, s, b); e.append(b); box.append(e);
  }
}
async function get(f, d, s, b) {
  if (f.size > 150 * 1048576 || !crypto.subtle) { location.href = "/file/" + f.id; return; }
  b.disabled = true;
  const bar = document.createElement("progress"); bar.max = f.size || 1; bar.value = 0; d.append(bar);
  const parts = []; let at = 0, tries = 0;
  while (at < f.size) {
    try {
      const r = await fetch("/file/" + f.id, { headers: { Range: `bytes=${at}-${Math.min(f.size, at + 4194304) - 1}` } });
      if (!r.ok) throw 0;
      const p = await r.arrayBuffer(); parts.push(p); at += p.byteLength; bar.value = at; tries = 0;
    } catch { if (++tries > 20) break; s.textContent = t("retry"); await wait(1500); }
  }
  bar.remove(); b.disabled = false;
  const blob = new Blob(parts, { type: "application/octet-stream" });
  if (at !== f.size || hex(await crypto.subtle.digest("SHA-256", await blob.arrayBuffer())) !== f.sha256) { s.textContent = t("bad"); return; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = f.name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000); s.textContent = size(f.size) + " · SHA-256 ✓";
}
let queue = Promise.resolve();
$("files").onchange = (e) => { for (const f of e.target.files) { const r = row(f.name, size(f.size)); $("sending").append(r.e); queue = queue.then(() => send(f, r)); } e.target.value = ""; };
async function send(f, { d, s }) {
  const bar = document.createElement("progress"); bar.max = f.size || 1; bar.value = 0; d.append(bar);
  let tries = 0;
  for (;;) {
    try {
      const r = await fetch("/begin", { method: "POST", body: JSON.stringify({ name: f.name, size: f.size, stamp: String(f.lastModified) }) });
      if (r.status === 507) { s.textContent = t("space"); bar.remove(); return; }
      if (!r.ok) throw 0;
      const u = await r.json(); let at = u.offset;
      for (;;) {
        const p = await f.slice(at, at + u.piece).arrayBuffer();
        const q = await fetch(`/up/${u.id}?offset=${at}`, { method: "PUT", body: p, headers: { "X-SHA256": hex(await crypto.subtle.digest("SHA-256", p)) } });
        const a = await q.json(); if (q.status !== 200 && q.status !== 409 && q.status !== 422) throw 0;
        at = a.offset; bar.value = at; tries = 0;
        if (a.sha256) { bar.remove(); s.textContent = `${size(f.size)} · ${t("sent")} · SHA-256 ✓`; s.title = a.sha256; return; }
      }
    } catch { if (++tries > 40) { s.textContent = t("failed"); bar.remove(); return; } s.textContent = t("retry"); await wait(1500); }
  }
}
words(); view("pair");
if (location.hash.length > 10) { const k = location.hash.slice(1); history.replaceState(null, "", "/"); pair(k); }
