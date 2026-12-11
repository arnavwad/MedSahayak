# Stage 2 — Plan

## The one-line pitch
**MedSahayak tells you what each tablet on your prescription is, what it is used for and how to take it,
in English, हिंदी or मराठी. It never guesses, and it warns you when two doctors gave you the same medicine.**

## MVP (built ✅) vs stretch
| Must-have (demo depends on it) | Status |
|---|---|
| F1 Prescription reader with "couldn't read" flags | ✅ `reader.py`, `prompts.py` |
| Core: identify the tablet (brand → ingredient) from photo, strip or typed name | ✅ `identify.py` (2.5 lakh products) |
| F2 Explain: what it is, used for, how to take, why (only if written), precautions | ✅ `pipeline.py`, `data/drug_kb.json` |
| F3 English / हिंदी / मराठी + voice | ✅ `i18n.py`, `tts.py` |
| History of past uses (opt-in, only in the browser on this device) | ✅ `history.py`, `web/app.js` |
| Safety: privacy shield, red flags, duplicates, guardrails | ✅ `privacy.py`, `safety.py` |

| Stretch (only after a full rehearsal works) | Effort |
|---|---|
| Jan Aushadhi generic finder with official price list (`janaushadhi.gov.in`) | 4–6 h |
| Add 25 more checked ingredients (aceclofenac, rabeprazole, cefixime, ondansetron, metronidazole…) | 1 h per 5 |
| Reminder calendar file (.ics) from the decoded schedule | 2 h |
| Voice input (Groq Whisper / Sarvam) for the Ask tab | 3 h |
| Printable "pill chart" with ☀️🌤️🌙 icons | 2 h |
| WhatsApp share of the explanation | 3 h |

## Architecture
See the Mermaid diagram in the README. Data flow, privacy first:
1. The photo is opened **on the device**. EXIF/GPS is dropped, and OCR finds printed personal details, which are blacked out. The user sees "What the AI sees" and can paint more.
2. Only the redacted image goes to the vision AI, which returns strict JSON (copy only, nulls for unclear).
3. Rules decode dose codes. The database identifies each tablet. Checked facts are attached with sources.
4. Safety rules run (no AI). The AI may re-phrase the facts simply, then a validator throws away any text with new numbers or "stop/change" advice.
5. Cards are drawn in the browser (all text escaped). Nothing is stored on the server: photos are processed in memory and dropped.

## Model / tool choices (free → fallback)
| Part | Free choice | Fallback |
|---|---|---|
| Read photo (handwriting) | Gemini `gemini-3.1-flash-lite` | `gemini-3.5-flash-lite` → `gemini-3.6-flash` → `gemini-3.8-flash` → Groq `llama-4-scout` (vision) → Ollama local |
| Re-phrase facts, answer questions | Gemini (same key) | Groq `llama-3.3-70b` → facts-only mode (no AI) |
| Identify tablet | Indian Medicine Dataset + rapidfuzz | — (never the AI) |
| "Used for" facts | `drug_kb.json` (NHS/MedlinePlus/NIH) | labelled AI summary (no doses or schedules; "ask your pharmacist"), openFDA label (public domain) for reference |
| Find personal details | Tesseract (eng+hin+mar) + regex | manual paint + "cover top %" |
| Hindi/Marathi | fixed templates + Gemini | templates + English details |
| Voice | gTTS | Gemini TTS (`TTS_PROVIDER=gemini`) |
| Hosting | Hugging Face Spaces (free CPU) | Docker on Render |

## 48-hour timeline (3 people) — the code is done, so time goes to quality, testing and the pitch
| Hours | P1 — AI lead (Python) | P2 — Data lead (Python) | P3 — UX + pitch |
|---|---|---|---|
| 0–2 | Run `check_setup.py`, get Gemini key, run `eval --live` | Run tests, read `identify.py` | Create HF Space, deploy v0 |
| 2–8 | Write 10 NEW synthetic prescriptions by hand (photos), measure reading accuracy | Spot-check 50 brands from local pharmacies; note misses | Native-speaker review of Hindi/Marathi strings (`i18n.py`, KB) |
| 8–16 | Tune `prompts.py` on failures; try `gemini-3.1-flash-lite` for speed | Add 10 KB entries (with sources) | Polish UI text, record backup demo video |
| 16–22 | Sleep in shifts | Sleep in shifts | Sleep in shifts |
| 22–32 | One stretch feature (reminders or Jan Aushadhi) | Pharmacist/medical-student review of KB + alerts | Slides (5), demo script, rehearse ×3 |
| 32–38 | Final `eval/run_eval.py --live` → numbers into slide 5 | Freeze data | Rehearse with judges' questions |
| 38 | **Feature freeze** | | |
| 38–48 | Bug fixes only, final deploy, submission form, buffer | | |
