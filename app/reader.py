"""Reads a Finnish official letter with explicit rules.

The one promise of this module: every finding carries the exact piece of the letter it came from.
If a rule does not match, the answer is "not found", never a guess.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from .dates import MONTHS, Computed, add_period, compute, find_dates

I = re.I
NUMBER_WORDS = {"yhden": 1, "kahden": 2, "kolmen": 3, "neljän": 4, "viiden": 5, "kuuden": 6}
SENDERS = [  # order matters: the more specific name first
    ("migri", r"\bMaahanmuuttovirasto|\bMigri\b"),
    ("dvv", r"\bDigi- ja väestötietovirasto|\bDVV\b"),
    ("vero", r"\bVerohallinto|\bOmaVero"),
    ("health", r"\bHUS\b|hyvinvointialue|poliklinikka|terveysasema|sairaala"),
    ("employment", r"työllisyysalue|työllisyyspalvelu|työvoimapalvelu|TE-toimisto"),
    ("landlord", r"isännöin|vuokranantaja"),
    ("kela", r"\bKela\b|Kansaneläkelaitos"),
    ("city", r"\b\w+n (?:kaupunki|kunta)\b"),
    ("company", r"\b(?:Oy|Oyj|Ab|Tmi)\b|työttömyyskassa"),
]


@dataclass
class Sentence:
    start: int
    end: int
    text: str


@dataclass
class Finding:
    kind: str
    value: object
    span: tuple[int, int] | None
    data: dict = field(default_factory=dict)


@dataclass
class Reading:
    text: str
    sentences: list[Sentence]
    sender: Finding | None = None
    letter_type: Finding | None = None
    sent: Finding | None = None
    outcome: Finding | None = None
    amount: Finding | None = None
    key_date: Finding | None = None
    reference: Finding | None = None
    actions: list[Finding] = field(default_factory=list)
    consequences: list[Finding] = field(default_factory=list)
    documents: list[Finding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    delivery: str = "post"
    unread_dates: list[Finding] = field(default_factory=list)

    def findings(self) -> list[Finding]:
        single = [self.sender, self.letter_type, self.sent, self.outcome, self.amount, self.key_date, self.reference]
        return [f for f in single if f] + self.actions + self.consequences + self.documents

    def explained(self) -> set[int]:
        spans = [f.span for f in self.findings() if f.span]
        return {i for i, s in enumerate(self.sentences) if any(a < s.end and b > s.start for a, b in spans)}


def unwrap(text: str) -> str:
    """Pasted letters break lines in the middle of a sentence. Join those, keeping every character position."""
    lines = text.split("\n")
    out = lines[0]
    for prev, line in zip(lines, lines[1:]):
        middle = len(prev) > 25 and not re.search(r"[.!?:]\s*$", prev) and re.match(r"[a-zåäö\d]", line)
        out += (" " if middle else "\n") + line
    return out


def split_sentences(text: str) -> list[Sentence]:
    """A new sentence starts after . ! ? followed by a capital letter, or on a new line.

    Finnish dates ("4.1.2027", "18. tammikuuta") do not break, because no capital letter follows the dot.
    """
    out = []
    for line in re.finditer(r"[^\n]+", text):
        pos = line.start()
        for m in re.finditer(r"[.!?]+\s+(?=[A-ZÅÄÖ])", line[0]):
            out.append((pos, line.start() + m.start() + 1))
            pos = line.start() + m.end()
        out.append((pos, line.end()))
    result = []
    for a, b in out:
        raw = text[a:b]
        a += len(raw) - len(raw.lstrip())
        b -= len(raw) - len(raw.rstrip())
        if b > a:
            result.append(Sentence(a, b, text[a:b]))
    return result


def looks_finnish(text: str) -> bool:
    """Common words, Finnish endings and the share of ä/ö. Short notices have few common words, so endings count."""
    words = re.findall(r"[a-zåäö]+", text.lower())
    common = {"on", "ja", "ei", "sinun", "sinulle", "voit", "jos", "tai", "viimeistään", "kuluessa", "mennessä",
              "päätös", "lasku", "eräpäivä", "hakemus", "euroa", "klo", "kirje", "olet", "tiedote", "kiitos"}
    endings = ("ssa", "ssä", "sta", "stä", "lle", "ksi", "mme", "taan", "tään", "nen", "ista", "istä")
    hits = sum(w in common or (len(w) > 4 and w.endswith(endings)) for w in words)
    swedish = sum(w in {"och", "att", "är", "för", "som", "till", "inte", "det"} for w in words)
    return hits >= 2 and hits > swedish and hits / len(words) > 0.06


def _first(sentences: list[Sentence], pattern: str, exclude: str | None = None):
    for s in sentences:
        m = re.search(pattern, s.text, I)
        if m and not (exclude and re.search(exclude, s.text, I)):
            return s, m
    return None


# ---- small, named patterns -------------------------------------------------
APPEAL = r"oikaisupyyn|päätökseen oikaisua|valitta(?:a|ma)|\bvalit(?:us|uksen)\b|valitusaika|hakea (?:siihen )?muutosta|muutosta .*hake|oikaisuvaatimu"
PARTIAL = r"osittain"
NEGATIVE = r"hylätty|hylännyt|ei ole (?:myöntänyt|myönnetty|hyväksytty)|ei myönnetä|emme myönnä|ei hyväksytä|ei voida hyväksyä|on kielteinen"
POSITIVE = r"\bon hyväksytty osittain|on myöntänyt|on myönnetty|\bsaat (?:yleistä |opinto|asumis|työttömyys|toimeentulo)|on hyväksytty|on myönteinen"
NO_ACTION = r"ei (?:enää )?tarvitse (?:enää )?(?:tehdä|toimittaa|lähettää|maksaa)|ei vaadi toimenpiteitä|ei edellytä toimenpiteitä"
SEND = (r"\btoimita\b|liitteiden (?:tulee|pitää) olla|(?:odotamme|tarvitsemme) sinulta|\btäytä\b|\bvastaa\b(?! puheluun)|\bpalauta\b|\banna (?:kirjallinen )?selvitys|pyydämme (?:kirjallista )?(?:vastaus|selvitys)|\blähetä\b|on toimitettava|on lähetettävä|\btäydennä\b|täydentää hakemus|selvitys on annettava|"
        r"pyydämme sinua (?:toimittamaan|lähettämään)")
PAY = r"\bmaksa\b|suorita maksu|maksettava viimeistään|maksuaika\w* on|maksamatonta|on maksettava|maksettava yhteensä|pyydämme (?:sinua )?maksamaan|eräpäivä"
CHECK = r"\btarkista\b.*(?:tiedot|ilmoituk)|tee korjaukset"
MOVE_OUT = r"asun(?:to|non|nosta).*(?:tyhj|luovut|muut)|muutettava pois"
APPOINT = r"tunnistautumassa viimeistään|tarkastuksesi on|vastaanottoaikasi on|tapaamisesi on|uusi aikasi on|sinu(?:lle|lla) on (?:varattu )?aika\b|vastaanotolle|haastattelu järjestetään|tapaaminen on"
PAST = r"pyysimme|alkuperäi|on peruttu|ei enää tarvitse|erääntyi|ei tarvitse enää"
TIME_LIMIT = (r"viimeistään|mennessä|määräai|kuluessa|saakka|valitusaika|vastausaika|maksuaika|palautusaika|eräpäivä|"
              r"\bennen\b.*\d|\bheti\b|välittömästi|viipymättä")
NOT_READER = r"saat (?:päätöksen|vastauksen)|lähetämme|ilmoitamme|käsittelemme|käsitellään|toimitetaan sinulle|kuluttua|olet jo maksanut|erääntyi"
PERIOD = re.compile(
    r"(?:(?P<n>\d+|" + "|".join(NUMBER_WORDS) + r")\)?\s+|\b(?=viikon|kuukauden))(?P<u>päivän|päivää|vuorokauden|vuorokautta|vrk:?n?|viikon|viikkoa|kuukauden|kuukautta)\b"
    r"(?P<rest>\s+(?:kuluessa|sisällä|aikana|päätöksen|tämän|tiedoksi))", I)
DOCS = {
    "rental_contract": r"vuokrasopimu", "payslip": r"palkkalaskelm", "bank_statement": r"tiliot(?:e|teet|teen)",
    "work_contract": r"työsopimu", "passport_copy": r"passi", "insurance": r"vakuutu(?:s|ksesta) ?(?:todistus)?|sairausvakuutu",
    "salary_certificate": r"palkkatodistu", "work_certificate": r"työtodistu", "written_statement": r"kirjallinen selvitys",
}
CONSEQUENCES = [
    ("decided_without", r"voidaan ratkaista|ratkaisemme asian|voimme hylätä"),
    ("late_interest", r"viivästyskorko"), ("collection", r"perint(?:ään|äkulu)"),
    ("no_show_fee", r"peruuttamattomasta"), ("benefit_risk", r"voi vaikuttaa .*(?:etuu|tuke)"),
    ("on_hold", r"käsittely keskeytyy"),
]


def _amount(sentences):
    best = None
    for s in sentences:
        for m in re.finditer(r"(\d{1,3}(?:[ .\u00a0]\d{3})+|\d+),(\d{2})\s*(?:€|euro\w*|eur\b)", s.text, I):
            value = f"{re.sub(r'[^0-9]', '', m[1])}.{m[2]}"
            if re.search(r"vuokra", s.text, I):
                role, rank = "rent", 1
            elif re.search(r"myöntänyt|myönnetty|\bsaat\b", s.text, I):
                role, rank = "receive", 1
            elif re.search(PAY + r"|yhteensä|avoin summa|määrätty", s.text, I):
                role, rank = "pay", 2
            else:
                role, rank = "unclear", 0
            if best is None or rank > best[0]:
                best = (rank, Finding("amount", value, (s.start, s.end), {"role": role}))
    return best[1] if best else None


def _sent_date(sentences):
    """The date of the letter: a date near the top, on a short line that is not a due date."""
    for s in sentences[:8]:
        if len(s.text) > 60 or re.search(r"eräpäivä|alkaen|klo", s.text, I):
            continue
        found = find_dates(s.text)
        if len(found) == 1:
            return Finding("sent", found[0].value, (s.start, s.end))
    return None


def _deadline(s: Sentence, r: Reading, sent: date | None) -> Finding | None:
    """A deadline stated in this sentence, or None."""
    if re.search(PAST + "|" + NOT_READER, s.text, I):
        return None
    end = re.search(r"\b(" + "|".join(MONTHS) + r")n loppuun mennessä", s.text, I)
    if end and sent:
        month = MONTHS[end[1].lower()]
        first = date(sent.year + (month < sent.month), month, 1)
        last = add_period(first, 1, "month") - timedelta(1)
        return Finding("key_date", last, (s.start, s.end), {"how": "stated", "safe": last, "year_guessed": True})
    for d in find_dates(s.text, sent):
        before, after = s.text[max(0, d.start - 30):d.start], s.text[d.end:d.end + 24]
        if re.search(r"viimeistään:?\s*(?:\w+na\s*)?$|(?:eräpäivä|määräaika)(?: on)?:?\s*$", before, I) or re.match(r"\s*(?:klo [\d.]+\s*)?mennessä", after, I):
            return Finding("key_date", d.value, (s.start, s.end), {"how": "stated", "safe": d.value, "year_guessed": d.year_guessed})
        if re.search(r"\bennen\s*$", before, I):  # "before 22 January" means the 21st at the latest
            last = d.value - timedelta(1)
            return Finding("key_date", last, (s.start, s.end), {"how": "stated", "safe": last, "year_guessed": d.year_guessed})
        if re.match(r"\s*(?:saakka|asti)", after, I) and re.search(r"maksuaika|vastausaika|palautusaika|määräaika|aikaa", s.text, I):
            return Finding("key_date", d.value, (s.start, s.end), {"how": "stated", "safe": d.value, "year_guessed": d.year_guessed})
    m = PERIOD.search(s.text)
    if not m or re.search(NOT_READER, s.text, I):
        return None
    if not m["n"] and re.search(r"(?:kymmene\w*|toista|seitsemän|kahdeksan|yhdeksän|muutaman|usean)\s*$", s.text[:m.start()], I):
        return None  # a number word we do not know: better unread than wrong
    n = 1 if not m["n"] else int(m["n"]) if m["n"].isdigit() else NUMBER_WORDS[m["n"].lower()]  # "viikon kuluessa" = one week
    u = m["u"].lower()
    unit = "week" if u.startswith("viikko") or u.startswith("viikon") else "month" if u.startswith("kuukau") else "day"
    if re.search(r"tiedoksi", s.text, I):
        anchor = "service"
    elif re.search(r"postit", s.text, I):
        anchor = "posted"
    elif re.search(r"päiväyks|päivämäär", s.text, I):
        anchor = "letter"
    else:
        return Finding("key_date", None, (s.start, s.end), {"how": "unknown_start", "amount": n, "unit": unit})
    if sent is None:
        return Finding("key_date", None, (s.start, s.end), {"how": "no_letter_date", "amount": n, "unit": unit})
    c: Computed = compute(sent, n, unit, anchor, r.delivery)
    sources = c.sources + (["kela37"] if n == 37 and r.sender and r.sender.value == "kela" else [])
    return Finding("key_date", c.due, (s.start, s.end),
                   {"how": "computed", "safe": c.safe, "steps": c.steps, "sources": sources, "anchor": anchor})


def read(text: str, sent_override: date | None = None, delivery: str | None = None) -> Reading:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = unwrap(text)
    ss = split_sentences(text)
    r = Reading(text, ss)
    if not looks_finnish(text):
        r.warnings.append("not_finnish")
        return r
    if delivery in ("post", "electronic"):
        r.delivery = delivery
    elif re.search(r"(?:lähetetty|annettu tiedoksi) sähköisesti", text, I):
        r.delivery = "electronic"

    head = ss[:4]
    for name, pat in SENDERS:
        hit = _first(head, pat)
        if hit:
            r.sender = Finding("sender", name, (hit[0].start, hit[0].end), {"name": hit[0].text})
            break

    r.sent = Finding("sent", sent_override, None, {"by_user": True}) if sent_override else _sent_date(ss)
    sent = r.sent.value if r.sent else None

    neg, pos = _first(ss, NEGATIVE, r"^jos\b|voimme"), _first(ss, POSITIVE)
    if neg or pos:
        s, _ = neg or pos
        part = next((x[0] for x in (pos, neg) if x and re.search(PARTIAL, x[0].text, I)), None)
        if part or (pos and neg):
            s = part or s
        r.outcome = Finding("outcome", "partial" if part or (pos and neg) else "negative" if neg else "positive", (s.start, s.end))

    r.amount = _amount(ss)
    ref = _first(ss, r"viite(?:numero\w*)?(?: on)?:?\s*((?:\d+ ?){2,})")
    if ref:
        r.reference = Finding("reference", ref[1][1].strip(), (ref[0].start, ref[0].end))

    # what the reader is asked to do
    no_action = _first(ss, NO_ACTION, r"^jos\b")
    for kind, pat, exc in [("pay", PAY, r"olet jo maksanut"), ("send_documents", SEND, r"et toimita|et täydennä|ei tarvitse|toimitetaan sinulle"),
                           ("check_details", CHECK, None), ("attend", APPOINT, r"^peru aika"), ("move_out", MOVE_OUT, None), ("appeal_optional", APPEAL, None)]:
        hit = _first(ss, pat, exc)
        if hit:
            r.actions.append(Finding(kind, kind, (hit[0].start, hit[0].end)))
    if no_action:
        r.actions = [a for a in r.actions if a.kind == "appeal_optional"]
    kinds = {a.kind for a in r.actions}

    for s in ss:
        for name, pat in CONSEQUENCES:
            if re.search(pat, s.text, I) and name not in [c.value for c in r.consequences]:
                r.consequences.append(Finding("consequence", name, (s.start, s.end)))
        if re.search(SEND + r"|tarvitsemme|puuttuu", s.text, I) and not re.search(r"^jos et", s.text, I):
            for name, pat in DOCS.items():
                if re.search(pat, s.text, I) and name not in [d.value for d in r.documents]:
                    r.documents.append(Finding("document", name, (s.start, s.end)))

    # the date to put in the calendar: something you must do, then an appointment, then the optional appeal
    must, optional, unclear = [], [], []
    for s in ss:
        d = _deadline(s, r, sent)
        if not d:
            continue
        is_appeal = bool(re.search(APPEAL, s.text, I))
        d.data["purpose"] = "appeal" if is_appeal else "act"
        (unclear if d.value is None else optional if is_appeal else must).append(d)
    if "attend" in kinds:
        for s in ss:
            if re.search(r"(?:klo|kello)\s*\d", s.text, I) and not re.search(r"mennessä|" + PAST, s.text, I) and (f := find_dates(s.text)):
                t = re.search(r"(?:klo|kello)\s*([\d.:]+(?:\s*[-–]\s*[\d.:]+)?)", s.text, I)
                must.append(Finding("key_date", f[0].value, (s.start, s.end),
                                    {"how": "stated", "safe": f[0].value, "purpose": "attend", "time": t[1].rstrip(".")}))
                break
    if "move_out" in kinds:
        for s in ss:
            if re.search(r"päättyy|" + MOVE_OUT, s.text, I) and (f := find_dates(s.text, sent)):
                must.append(Finding("key_date", f[-1].value, (s.start, s.end), {"how": "stated", "safe": f[-1].value, "purpose": "act"}))
                break
    if no_action:
        must = []
    pool = sorted(must, key=lambda f: f.value) or sorted(optional, key=lambda f: f.value) or unclear
    r.key_date = pool[0] if pool else None
    if len({f.value for f in must}) > 1:
        r.warnings.append("several_dates")

    # Safety net. Any time limit or later date we did not explain is shown to the reader, never dropped silently.
    used = {r.key_date.span} if r.key_date and r.key_date.value else set()
    for s in ss:
        if (s.start, s.end) in used:
            continue
        later = [d for d in find_dates(s.text, sent) if sent is None or d.value > sent]
        limit = re.search(TIME_LIMIT, s.text, I) and not used and not no_action and not re.search(PAST, s.text, I)
        if later or limit:
            r.unread_dates.append(Finding("unread_date", later[0].value if later else None, (s.start, s.end)))

    r.letter_type = _letter_type(r, ss, {a.kind for a in r.actions})
    return r


def _letter_type(r: Reading, ss: list[Sentence], kinds: set[str]) -> Finding:
    reminder = _first(ss, r"maksumuistutus|^(?:\w+ )?muistutus$")
    if reminder:
        return Finding("type", "reminder", (reminder[0].start, reminder[0].end))
    for kind, name in [("attend", "appointment"), ("send_documents", "info_request"), ("pay", "invoice")]:
        a = next((a for a in r.actions if a.kind == kind), None)
        if a and not r.outcome and not (name == "invoice" and _first(ss[:6], r"^päätös\b")):
            return Finding("type", name, a.span)
    title = _first(ss[:6], r"^(?:viranhaltija)?päätös\b")
    if r.outcome or title:
        return Finding("type", "decision", r.outcome.span if r.outcome else (title[0].start, title[0].end))
    return Finding("type", "notice", None)
