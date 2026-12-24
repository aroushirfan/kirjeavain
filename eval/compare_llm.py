"""Rules, a model alone, and rules + a model that may only point. Needs KIRJE_LLM_URL.  python -m eval.compare_llm final"""
import re
import sys

from app.llm import chat, point_at_date, settings
from app.reader import read
from eval.run import load

FREE = """Read this Finnish official letter. By which date must the reader act, pay, reply, appeal or arrive?
Work the date out if the letter gives a number of days. Letters by post count as received 7 days after the letter date.
Answer only with the date as YYYY-MM-DD, or NONE."""


def main(name: str) -> None:
    print("model:", settings()["model"], "| set:", name)
    tally = {k: [0, 0, 0] for k in ("rules", "model alone", "rules + pointing")}  # right, wrong, missed

    def add(who, got, gold):
        tally[who][0 if got == gold else 2 if got == "" else 1] += 1

    for it in load(name):
        gold, r = it["gold"]["key_date"], read(it["text"])
        rules = r.key_date.value.isoformat() if r.key_date and r.key_date.value else ""
        m = re.search(r"\d{4}-\d{2}-\d{2}", chat(FREE, it["text"]))
        alone = m[0] if m else ""
        both = rules
        if not rules and r.unread_dates and (f := point_at_date(r)):
            both = f.value.isoformat()
        add("rules", rules, gold), add("model alone", alone, gold), add("rules + pointing", both, gold)
        print(f"{it['gold']['id']}  gold={gold or '-':<10}  rules={rules or '-':<10}  alone={alone or '-':<10}  both={both or '-'}")
    for k, (a, b, c) in tally.items():
        print(f"{k:<17} right {a}, confident but wrong {b}, missed {c}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "final")
