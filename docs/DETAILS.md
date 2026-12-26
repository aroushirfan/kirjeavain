# Kirjeavain, details for developers

The simple version is in the [README](../README.md).

Kirjeavain means "letter key" in Finnish. You paste a Finnish official letter and it tells you, in English or Urdu, who sent it, what they want, and the date you must act by. Every answer points at the sentence it came from.

![English view](01-english.png)

## The problem

Letters from Kela, Migri, the tax office or a hospital come in formal Finnish. A translation gives you the words, but not the thing you need most, which is the last day to act. Many letters do not even print that day. They say "30 days from being informed", and you have to know that a posted letter counts as received seven days after it was sent.

## What it does

- Finds the sender, the type of letter, the amount, the documents mentioned and what happens if you do nothing.
- Works out the deadline and shows each step of the counting, with a link to the official rule and the day it was checked.
- Gives an earlier safe date that does not depend on postal days or weekends.
- Says "I could not work out the date" when it cannot, and marks the sentence to read.
- Shows the same result in English and Urdu, and saves the date to a calendar file.

It is information, not legal advice. Letters are read in memory and are not saved.

## Run it

```
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 4320
```

Open http://127.0.0.1:4320 and click "Decision with appeal". No API key is needed.

Demo in one minute
1. Click "Decision with appeal", open "How I counted", then switch to Urdu.
2. Click "No date on the letter". It asks for the date. Type 11 January 2027 and press "Explain it".
3. Click "Wording it cannot read". It admits it does not know.

## How well it works

All 71 letters are made up. The expected answers for each set were written before the rules were run on it.

| Set | Letters | Everything right, first run | Deadline right, first run | Confident but wrong dates, first run |
|---|---|---|---|---|
| Held-out | 21 | 20 | 21 | 0 |
| Stress, harder wording | 12 | 0 | 3 | 2 |
| Fresh, written after the first fixes | 14 | 1 | 7 | 1 |
| **Final, never used for fixing** | **12** | **4** | **9 (75%, 95% interval 47% to 91%)** | **0** |

There is also a development set of 12 letters that the rules were built on, so its score means nothing.

**The final row is the honest one.** The held-out score looks great because the same author wrote those letters and the rules in the same style. When the wording changed, the score fell. After the fixes the older sets score much higher, but they were used for fixing, so those numbers are only regression checks (`eval/results/current.txt`).

In the final set all three missed deadlines were shown to the reader as "I could not work this out", so none was hidden.

### Rules against a small language model

A small open model (Qwen3.5 0.8B, running on a laptop) was given the same 12 final letters.

| Method | Deadline right | Confident but wrong | Missed |
|---|---|---|---|
| Rules | 9 | 0 | 3 |
| Model alone | 3 | 9 | 0 |
| Rules, and the model may only point at a sentence | 9 | 0 | 3 |

The small model always gave a date and was wrong 9 times out of 12. When it was only allowed to point at a sentence it did no harm, but it did not help either. A larger model would probably do better, but none was tested.

```
.venv\Scripts\python -m eval.run final -v
.venv\Scripts\python -m pytest -q
```

## Optional language model

Off by default. Set `KIRJE_LLM_URL` (any OpenAI-compatible server), `KIRJE_LLM_MODEL` and, if needed, `KIRJE_LLM_KEY`. The model only returns a sentence number. Code reads the date from that sentence, and the card says it came from a model. Finnish personal identity codes are removed first, but names and addresses are not, so an outside service would see the rest of the letter.

## Limits

- Tested on made-up letters only. Real letters are longer and will be harder.
- The Urdu text was drafted with AI and still needs a check by a native speaker.
- The buttons and labels around the letter are only in English.
- It cannot read scans or photos.
- Deadline rules were checked on 24 December 2026 and can change. Special cases, such as letters delivered with a signed receipt, are not covered.

## Rules used

- [Suomi.fi, making an appeal to the administrative court](https://www.suomi.fi/citizen/rights-and-participation-in-society/legal-and-consumer-protection/guide/appealing-a-decision-made-by-an-authority/making-an-appeal-to-the-administrative-court)
- [Kela, appeal procedure](https://www.kela.fi/appeal-procedure)
- [European e-Justice Portal, Finnish time limits and non-working days](https://e-justice.europa.eu/pdf-export/1742_en)

Built in December 2026 with Claude Code.
