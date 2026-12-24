"""Turns findings into short English and Urdu text. Fixed sentences only, so nothing can be made up here.

The Urdu was drafted with AI help and must be checked by a native speaker before real use.
"""
from __future__ import annotations

from datetime import date

from .dates import RULES
from .reader import Finding, Reading

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "ur": ["جنوری", "فروری", "مارچ", "اپریل", "مئی", "جون", "جولائی", "اگست", "ستمبر", "اکتوبر", "نومبر", "دسمبر"],
}
DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "ur": ["پیر", "منگل", "بدھ", "جمعرات", "جمعہ", "ہفتہ", "اتوار"],
}


def show(d: date, lang: str) -> str:
    comma = "،" if lang == "ur" else ""
    return f"{DAYS[lang][d.weekday()]}{comma} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"


T = {
    "sender": {
        "kela": ("Kela, the Social Insurance Institution", "کیلا، سماجی بیمہ کا ادارہ"),
        "migri": ("Migri, the Finnish Immigration Service", "میگری، فن لینڈ کا امیگریشن ادارہ"),
        "vero": ("The Tax Administration (Vero)", "ٹیکس کا ادارہ (ویرو)"),
        "dvv": ("DVV, the population register office", "ڈی وی وی، آبادی کے اندراج کا ادارہ"),
        "health": ("Public health care", "سرکاری صحت کی خدمات"),
        "employment": ("Employment services", "روزگار کی خدمات"),
        "landlord": ("Your landlord or building manager", "آپ کے مالک مکان یا عمارت کی انتظامیہ"),
        "city": ("A city or municipality", "شہر یا بلدیہ"),
        "company": ("A company or fund", "ایک کمپنی یا فنڈ"),
    },
    "type": {
        "decision": ("This is a decision.", "یہ ایک فیصلہ ہے۔"),
        "info_request": ("They are asking you for more information.", "وہ آپ سے مزید معلومات مانگ رہے ہیں۔"),
        "invoice": ("This is a bill.", "یہ ایک بل ہے۔"),
        "reminder": ("This is a payment reminder.", "یہ ادائیگی کی یاد دہانی ہے۔"),
        "appointment": ("This is an appointment.", "یہ ملاقات کے وقت کی اطلاع ہے۔"),
        "notice": ("This looks like general information.", "یہ عام معلومات کا خط لگتا ہے۔"),
    },
    "outcome": {
        "positive": ("The answer looks positive.", "جواب آپ کے حق میں لگتا ہے۔"),
        "negative": ("The answer looks negative.", "جواب آپ کے خلاف لگتا ہے۔"),
        "partial": ("Part was accepted and part was not.", "کچھ حصہ منظور ہوا ہے اور کچھ نہیں۔"),
    },
    "action": {
        "pay": ("Pay the amount.", "رقم ادا کریں۔"),
        "send_documents": ("Send what they ask for.", "جو چیزیں مانگی گئی ہیں وہ بھیجیں۔"),
        "attend": ("Be there, or tell them if you cannot.", "وقت پر پہنچیں، یا نہ آ سکیں تو انہیں بتائیں۔"),
        "check_details": ("Check the details and correct them if they are wrong.", "تفصیلات دیکھیں اور غلط ہوں تو درست کریں۔"),
        "move_out": ("The home must be empty by the date.", "اس تاریخ تک گھر خالی کرنا ہے۔"),
        "appeal_optional": ("You can appeal if you disagree. You do not have to.", "اگر آپ متفق نہیں تو اپیل کر سکتے ہیں۔ یہ لازمی نہیں ہے۔"),
    },
    "document": {
        "rental_contract": ("Rental agreement", "کرایہ نامہ"), "payslip": ("Payslip", "تنخواہ کی پرچی"),
        "bank_statement": ("Bank statement", "بینک اسٹیٹمنٹ"), "work_contract": ("Employment contract", "ملازمت کا معاہدہ"),
        "passport_copy": ("Copy of your passport", "پاسپورٹ کی نقل"), "insurance": ("Proof of insurance", "بیمہ کا ثبوت"),
        "salary_certificate": ("Salary certificate", "تنخواہ کا سرٹیفکیٹ"), "work_certificate": ("Certificate of employment", "ملازمت کا سرٹیفکیٹ"),
        "written_statement": ("Written statement", "تحریری بیان"),
    },
    "consequence": {
        "decided_without": ("If you do nothing, they can decide without your answer.", "اگر آپ کچھ نہ کریں تو وہ آپ کے جواب کے بغیر فیصلہ کر سکتے ہیں۔"),
        "late_interest": ("Paying late adds interest.", "دیر سے ادائیگی پر سود لگے گا۔"),
        "collection": ("An unpaid bill can go to debt collection.", "ادا نہ کیا گیا بل وصولی کے ادارے کو جا سکتا ہے۔"),
        "no_show_fee": ("There is a fee if you miss it without cancelling.", "منسوخ کیے بغیر نہ آنے پر فیس لگے گی۔"),
        "benefit_risk": ("It can affect your benefit.", "اس سے آپ کی مالی امداد پر اثر پڑ سکتا ہے۔"),
        "on_hold": ("Your application is on hold until they get it.", "یہ ملنے تک آپ کی درخواست رکی رہے گی۔"),
    },
}
AMOUNT = {
    "pay": ("To pay: {v} €", "ادا کرنے کی رقم: {v} €"), "receive": ("You get: {v} €", "آپ کو ملے گا: {v} €"),
    "rent": ("Rent mentioned: {v} €", "کرایہ: {v} €"), "unclear": ("Amount mentioned: {v} €", "خط میں رقم: {v} €"),
}
UNITS = {"day": ("days", "دن"), "week": ("weeks", "ہفتے"), "month": ("months", "مہینے")}


def pair(t: tuple[str, str], **kw) -> dict:
    return {"en": t[0].format(**kw), "ur": t[1].format(**kw)}


def dated(en: str, ur: str, d: date, **kw) -> dict:
    return {"en": en.format(d=show(d, "en"), **kw), "ur": ur.format(d=show(d, "ur"), **kw)}


def card(section: str, text: dict, f: Finding | None, **extra) -> dict:
    return {"section": section, "text": text, "source": list(f.span) if f and f.span else None, **extra}


def _steps(steps: list[dict]) -> list[dict]:
    out = []
    for s in steps:
        d = s["date"]
        if s["k"] == "sent":
            out.append(dated("Letter date: {d}", "خط کی تاریخ: {d}", d))
        elif s["k"] == "informed":
            how = ("electronic", "الیکٹرانک") if s["delivery"] == "electronic" else ("post", "ڈاک")
            out.append({"en": f"Counted as received {s['days']} days later ({how[0]}): {show(d, 'en')}",
                        "ur": f"{s['days']} دن بعد موصول شمار ہوگا ({how[1]}): {show(d, 'ur')}"})
        elif s["k"] == "period":
            u = UNITS[s["unit"]]
            out.append({"en": f"Plus {s['amount']} {u[0]}: {show(d, 'en')}", "ur": f"مزید {s['amount']} {u[1]}: {show(d, 'ur')}"})
        else:
            out.append(dated("That is a weekend or holiday, so the next working day: {d}", "وہ چھٹی کا دن ہے، اس لیے اگلا کام کا دن: {d}", d))
    return out


def _date_card(r: Reading) -> dict:
    k = r.key_date
    if not k:
        if r.unread_dates:
            return card("date", {"en": "I could not work out the date to act by. Read the marked sentences or ask for help.",
                                 "ur": "میں آخری تاریخ معلوم نہیں کر سکا۔ نشان زدہ جملے پڑھیں یا مدد لیں۔"}, None, state="unknown")
        return card("date", {"en": "I did not find a date you must act by.", "ur": "مجھے کوئی آخری تاریخ نہیں ملی۔"}, None, state="none")
    if k.value is None:
        n, u = k.data["amount"], UNITS[k.data["unit"]]
        need = k.data["how"] == "no_letter_date"
        return card("date", {
            "en": f"You have {n} {u[0]}, but " + ("the letter has no date I can read. Add the letter date above." if need else "I cannot tell which day it starts from. Ask the sender."),
            "ur": f"آپ کے پاس {n} {u[1]} ہیں، لیکن " + ("مجھے خط کی تاریخ نہیں ملی۔ اوپر خط کی تاریخ لکھیں۔" if need else "یہ واضح نہیں کہ گنتی کس دن سے شروع ہوتی ہے۔ بھیجنے والے سے پوچھیں۔"),
        }, k, state="unknown")
    purpose = k.data.get("purpose")
    if purpose == "attend":
        t = f" {k.data['time']}" if k.data.get("time") else ""
        text = {"en": f"Be there on {show(k.value, 'en')}{', at' + t if t else ''}", "ur": f"{show(k.value, 'ur')} کو پہنچیں{'، وقت' + t if t else ''}"}
    elif purpose == "appeal":
        text = dated("Last day to appeal: {d}", "اپیل کی آخری تاریخ: {d}", k.value)
    else:
        text = dated("Do it by {d}", "{d} تک یہ کام کریں", k.value)
    extra = {"state": "found", "iso": k.value.isoformat(), "safe_iso": k.data["safe"].isoformat(), "steps": _steps(k.data.get("steps", [])),
             "rules": [RULES[x] for x in k.data.get("sources", [])]}
    if k.data["safe"] < k.value:
        extra["safe"] = dated("Safer to finish by {d}. That does not depend on postal days or weekends.",
                              "بہتر ہے کہ {d} تک کر لیں۔ یہ ڈاک کے دنوں یا چھٹیوں پر منحصر نہیں۔", k.data["safe"])
    if k.data.get("year_guessed"):
        extra["note"] = {"en": "The letter does not give the year. I took the next one after the letter date.",
                         "ur": "خط میں سال نہیں لکھا۔ میں نے خط کی تاریخ کے بعد والا سال لیا ہے۔"}
    return card("date", text, k, **extra)


def explain(r: Reading, suggestion: Finding | None = None) -> dict:
    if "not_finnish" in r.warnings:
        return {"ok": False, "error": {"en": "This does not look like a Finnish letter, so I will not guess.", "ur": "یہ فینیش زبان کا خط نہیں لگتا، اس لیے میں اندازہ نہیں لگاؤں گا۔"}}
    cards = []
    if r.sender:
        cards.append(card("who", pair(T["sender"][r.sender.value]), r.sender))
    else:
        cards.append(card("who", {"en": "I could not tell who sent this.", "ur": "میں نہیں جان سکا کہ یہ کس نے بھیجا ہے۔"}, None))
    cards.append(card("what", pair(T["type"][r.letter_type.value]), r.letter_type if r.letter_type.span else None))
    if r.outcome:
        cards.append(card("what", pair(T["outcome"][r.outcome.value]), r.outcome))
    cards.append(_date_card(r))
    if suggestion:
        cards.append(card("date", dated("The language model pointed here: {d}. Please check it yourself.", "لینگویج ماڈل نے یہاں اشارہ کیا: {d}۔ براہ کرم خود دیکھ لیں۔", suggestion.value),
                          suggestion, state="suggested"))
    cards += [card("do", pair(T["action"][a.value]), a) for a in r.actions]
    cards += [card("documents", pair(T["document"][d.value]), d) for d in r.documents]
    if r.amount:
        cards.append(card("money", pair(AMOUNT[r.amount.data["role"]], v=r.amount.value), r.amount))
    if r.reference:
        cards.append(card("money", pair(("Reference number: {v}", "حوالہ نمبر: {v}"), v=r.reference.value), r.reference))
    cards += [card("if_not", pair(T["consequence"][c.value]), c) for c in r.consequences]
    for u in r.unread_dates:
        text = (dated("Another date in the letter: {d}. I did not explain it, so check this sentence.", "خط میں ایک اور تاریخ ہے: {d}۔ میں نے اس کی وضاحت نہیں کی، یہ جملہ دیکھیں۔", u.value)
                if u.value else {"en": "This sentence mentions a time limit I could not read.", "ur": "اس جملے میں ایک مدت ہے جو میں نہیں پڑھ سکا۔"})
        cards.append(card("check", text, u))
    if "several_dates" in r.warnings:
        cards.append(card("check", {"en": "There is more than one date to act by. The first one is shown above.", "ur": "ایک سے زیادہ آخری تاریخیں ہیں۔ اوپر سب سے پہلی دکھائی گئی ہے۔"}, None))
    done = r.explained()
    return {"ok": True, "cards": cards, "text": r.text, "delivery": r.delivery,
            "sent": r.sent.value.isoformat() if r.sent else None,
            "sentences": [{"start": s.start, "end": s.end, "explained": i in done} for i, s in enumerate(r.sentences)],
            "coverage": {"explained": len(done), "total": len(r.sentences)}}
