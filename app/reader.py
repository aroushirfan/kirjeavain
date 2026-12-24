"""Reads a Finnish official letter with explicit rules.

The one promise of this module: every finding carries the exact piece of the letter it came from.
If a rule does not match, the answer is "not found", never a guess.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .dates import Computed, compute, find_dates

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

    def findings(self) -> list[Finding]:
        single = [self.sender, self.letter_type, self.sent, self.outcome, self.amount, self.key_date, self.reference]
        return [f for f in single if f] + self.actions + self.consequences + self.documents

    def explained(self) -> set[int]:
        spans = [f.span for f in self.findings() if f.span]
        return {i for i, s in enumerate(self.sentences) if any(a < s.end and b > s.start for a, b in spans)}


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
APPEAL = r"valitta(?:a|ma)|\bvalit(?:us|uksen)\b|valitusaika|hakea (?:siihen )?muutosta|muutosta .*hake|oikaisuvaatimu"
NEGATIVE = r"hylätty|hylännyt|ei ole myöntänyt|ei myönnetä|ei hyväksytä|ei voida hyväksyä|on kielteinen"
POSITIVE = r"on myöntänyt|on myönnetty|\bsaat (?:yleistä |opinto|asumis|työttömyys|toimeentulo)|on hyväksytty|on myönteinen"
NO_ACTION = r"ei tarvitse tehdä|ei vaadi toimenpiteitä|ei edellytä toimenpiteitä"
SEND = (r"\btoimita\b|\blähetä\b|on toimitettava|on lähetettävä|\btäydennä\b|täydentää hakemus|selvitys on annettava|"
        r"pyydämme sinua (?:toimittamaan|lähettämään)")
PAY = r"\bmaksa\b|on maksettava|maksettava yhteensä|pyydämme (?:sinua )?maksamaan|eräpäivä"
CHECK = r"\btarkista\b.*(?:tiedot|ilmoituk)|tee korjaukset"
APPOINT = r"sinu(?:lle|lla) on (?:varattu )?aika|vastaanotolle|haastattelu järjestetään|tapaaminen on"
NOT_READER = r"käsittelemme|käsitellään|toimitetaan sinulle|kuluttua|olet jo maksanut|erääntyi"
PERIOD = re.compile(
    r"(?P<n>\d+|" + "|".join(NUMBER_WORDS) + r")\s+(?P<u>päivän|päivää|vuorokauden|vuorokautta|vrk:?n?|viikon|viikkoa|kuukauden|kuukautta)\b"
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
    for d in find_dates(s.text):
        before, after = s.text[max(0, d.start - 30):d.start], s.text[d.end:d.end + 24]
        if re.search(r"viimeistään\s*(?:\w+na\s*)?$|eräpäivä(?: on)?:?\s*$", before, I) or re.match(r"\s*(?:klo [\d.]+\s*)?mennessä", after, I):
            return Finding("key_date", d.value, (s.start, s.end), {"how": "stated", "safe": d.value})
    m = PERIOD.search(s.text)
    if not m or re.search(NOT_READER, s.text, I):
        return None
    n = int(m["n"]) if m["n"].isdigit() else NUMBER_WORDS[m["n"].lower()]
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
        r.outcome = Finding("outcome", "negative" if neg else "positive", (s.start, s.end))

    r.amount = _amount(ss)
    ref = _first(ss, r"viite(?:numero\w*)?(?: on)?:?\s*((?:\d+ ?){2,})")
    if ref:
        r.reference = Finding("reference", ref[1][1].strip(), (ref[0].start, ref[0].end))

    # what the reader is asked to do
    no_action = _first(ss, NO_ACTION, r"^jos\b")
    for kind, pat, exc in [("pay", PAY, r"olet jo maksanut"), ("send_documents", SEND, r"et toimita|et täydennä|ei tarvitse|toimitetaan sinulle"),
                           ("check_details", CHECK, None), ("attend", APPOINT, r"peru aika"), ("appeal_optional", APPEAL, None)]:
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
            if re.search(r"klo\s*\d", s.text, I) and not re.search(r"mennessä", s.text, I) and (f := find_dates(s.text)):
                t = re.search(r"klo\s*([\d.:]+(?:\s*[-–]\s*[\d.:]+)?)", s.text, I)
                must.append(Finding("key_date", f[0].value, (s.start, s.end),
                                    {"how": "stated", "safe": f[0].value, "purpose": "attend", "time": t[1].rstrip(".")}))
                break
    if no_action:
        must = []
    pool = sorted(must, key=lambda f: f.value) or sorted(optional, key=lambda f: f.value) or unclear
    r.key_date = pool[0] if pool else None
    if len({f.value for f in must}) > 1:
        r.warnings.append("several_dates")

    r.letter_type = _letter_type(r, ss, kinds)
    return r


def _letter_type(r: Reading, ss: list[Sentence], kinds: set[str]) -> Finding:
    reminder = _first(ss, r"maksumuistutus|^muistutus$")
    if reminder:
        return Finding("type", "reminder", (reminder[0].start, reminder[0].end))
    for kind, name in [("attend", "appointment"), ("pay", "invoice"), ("send_documents", "info_request")]:
        a = next((a for a in r.actions if a.kind == kind), None)
        if a and not r.outcome:
            return Finding("type", name, a.span)
    if r.outcome:
        return Finding("type", "decision", r.outcome.span)
    return Finding("type", "notice", None)
