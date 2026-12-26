# Kirjeavain

Paste an official Finnish letter and see in simple English or Urdu **who sent it, what they want, and the last day to act.** The name means "letter key" in Finnish.

![A letter on the left, and the explanation on the right](docs/01-english.png)

## The problem
Letters from Kela, Migri, the tax office or a hospital use difficult Finnish. A translator gives you the words, but often not the most important thing, the last day to act. Many letters only say "30 days after you were informed", and you have to know how to count it.

## What it does
- Finds who sent the letter, what kind it is, and what they want.
- Counts the last day for you and shows how it counted.
- Shows the sentence behind each answer, so you can check it.
- Says **"I could not work out the date"** when it isn't sure.
- Can add the date to your calendar.

| In Urdu | When it doesn't know |
|---|---|
| ![The same letter explained in Urdu](docs/02-urdu.png) | ![It says that it could not work out the date](docs/03-says-it-does-not-know.png) |

Your letter is not saved. This is help and not legal advice, so always check the letter too.

## Try it
You need [Python](https://www.python.org/downloads/) and Windows. Open PowerShell in this folder and paste these lines one by one.

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 4320
```

Open http://127.0.0.1:4320 and click "Decision with appeal". You don't need an account or a key.

## Does it work?
I tested it on 12 new made-up letters. The date was right for 9 of them. For the other 3 it said that it didn't know, and it never gave a wrong date.

A very small AI got only 3 right on the same letters, and it was sure about 9 wrong dates. That's why this uses clear rules and not AI.

## Is it finished?
It works, but it is not ready for real life yet. What is left:
- Test it with real letters. All the letters so far are made up.
- Let a native speaker check the Urdu, because AI helped to write it.
- Read photos and scans, which it can't do now.

All test numbers and the official rules it uses are in [docs/DETAILS.md](docs/DETAILS.md).

Built in December 2026 with Claude Code.
