const $ = (id) => document.getElementById(id);
const samples = JSON.parse($("samples").textContent);
let lang = "en", last = null;

const HEAD = {
  date: ["By when", "کب تک"], do: ["What to do", "کیا کرنا ہے"], documents: ["What they mention", "کون سی چیزیں"],
  who: ["Who sent it", "کس نے بھیجا"], what: ["What it is", "یہ کیا ہے"], money: ["Money", "رقم"],
  if_not: ["If you do nothing", "اگر کچھ نہ کریں"], check: ["Check these yourself", "یہ خود دیکھیں"],
};
const UI = {
  how: ["How I counted", "گنتی کیسے ہوئی"], rule: ["Rule used", "استعمال شدہ اصول"], checked: ["checked", "دیکھا گیا"],
  cal: ["Add to calendar", "کیلنڈر میں شامل کریں"], show: ["Show the sentence", "جملہ دکھائیں"], nosrc: ["No sentence to show", "کوئی جملہ نہیں"],
};
const t = (p) => p[lang === "ur" ? 1 : 0];
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };

function drawLetter(active) {
  const box = $("marked"); box.replaceChildren(); box.hidden = false;
  let pos = 0;
  for (const s of last.sentences) {
    box.append(last.text.slice(pos, s.start));
    const on = active && active[0] < s.end && active[1] > s.start;
    const span = el("span", last.text.slice(s.start, s.end), on ? "on" : s.explained ? "yes" : "");
    box.append(span); pos = s.end;
    if (on) span.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  box.append(last.text.slice(pos));
  $("coverage").textContent = `${last.coverage.explained} of ${last.coverage.total} lines are used in the explanation (yellow). Read the rest too.`;
}

function calendar(iso, title) {
  const day = iso.replaceAll("-", ""), next = new Date(iso + "T00:00:00Z"); next.setUTCDate(next.getUTCDate() + 1);
  const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kirjeavain//EN", "BEGIN:VEVENT", `UID:${day}-${Date.now()}@kirjeavain`,
    `DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d+/g, "")}`, `DTSTART;VALUE=DATE:${day}`, `DTEND;VALUE=DATE:${next.toISOString().slice(0, 10).replaceAll("-", "")}`,
    `SUMMARY:${title}`, "END:VEVENT", "END:VCALENDAR"].join("\r\n");
  const a = el("a"); a.href = URL.createObjectURL(new Blob([ics], { type: "text/calendar" })); a.download = `letter-${iso}.ics`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function draw() {
  const out = $("cards"); out.replaceChildren(); out.dir = lang === "ur" ? "rtl" : "ltr"; out.lang = lang;
  if (!last) return;
  for (const [key, name] of Object.entries(HEAD)) {
    const cards = last.cards.filter((c) => c.section === key);
    if (!cards.length) continue;
    const g = el("div", "", "group"); g.append(el("h3", t(name)));
    for (const c of cards) {
      const b = el("div", "", `card ${key} ${c.state || ""}`);
      b.append(el("b", c.text[lang]));
      if (c.safe) b.append(el("small", c.safe[lang]));
      if (c.note) b.append(el("small", c.note[lang]));
      if (c.steps?.length) { const d = el("details"); d.append(el("summary", t(UI.how))); const ol = el("ol"); c.steps.forEach((s) => ol.append(el("li", s[lang]))); d.append(ol);
        for (const r of c.rules) { const p = el("small", `${t(UI.rule)}: `), a = el("a", r.name); a.href = r.url; a.target = "_blank"; a.rel = "noreferrer"; p.append(a, ` (${t(UI.checked)} ${r.checked})`); d.append(p); }
        b.append(d); }
      const row = el("div");
      if (c.source) { b.dataset.src = "1"; const s = el("button", t(UI.show)); s.onclick = () => drawLetter(c.source); row.append(s); }
      if (c.iso) { const k = el("button", t(UI.cal)); k.onclick = () => calendar(c.safe_iso, "Letter: last safe day"); row.append(" ", k); }
      b.append(row); g.append(b);
    }
    out.append(g);
  }
}

async function explain() {
  $("error").textContent = "";
  const body = { text: $("text").value, sent: $("sent").value || null, delivery: $("delivery").value || null, use_model: $("model")?.checked || false };
  if (body.text.trim().length < 20) { $("error").textContent = "Paste the letter text first (at least 20 characters)."; return; }
  $("go").disabled = true;
  try {
    const res = await fetch("/api/read", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (!res.ok) throw new Error("The letter could not be read. Check the text and the date.");
    if (!data.ok) { last = null; $("marked").hidden = true; $("coverage").textContent = ""; draw(); $("error").textContent = data.error[lang]; return; }
    last = data; if (data.sent) $("sent").value = data.sent;
    drawLetter(); draw();
    if (data.model_error) $("error").textContent = "The language model did not answer. This is the rule-based result.";
  } catch (e) { $("error").textContent = e.message; } finally { $("go").disabled = false; }
}

$("go").onclick = explain;
document.querySelectorAll("[data-sample]").forEach((b) => { b.onclick = () => { $("text").value = samples[b.dataset.sample].text; $("sent").value = ""; $("delivery").value = ""; explain(); }; });
document.querySelectorAll("[data-lang]").forEach((b) => { b.onclick = () => { lang = b.dataset.lang; document.querySelectorAll("[data-lang]").forEach((x) => x.setAttribute("aria-pressed", x === b)); draw(); }; });
$("pdf").onchange = async () => {
  const f = $("pdf").files[0]; if (!f) return;
  const form = new FormData(); form.append("file", f);
  const res = await fetch("/api/pdf", { method: "POST", body: form }), data = await res.json();
  if (res.ok) { $("text").value = data.text; $("sent").value = ""; explain(); } else $("error").textContent = data.detail;
};
