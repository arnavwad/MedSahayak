---
title: MedSahayak AI
emoji: 💊
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# 💊 MedSahayak AI — a chat assistant that explains your prescription

**Chat with MedSahayak in English, हिंदी or मराठी. Tell it what you need in your own words; it answers like a kind pharmacist
friend and offers three things: read a prescription (what each tablet is, what it is for, how to take it as written, and
why it was likely given), look up any medicine, and find the same medicine for less: same-salt brands and Jan Aushadhi
generics with prices. A Gemini AI agent decides which tools to use; simple commands like "read prescription" work
instantly, even offline.**

Built for *HealGen S2 — Accessible Healthcare & Diagnostics*. For understanding only: not a diagnosis.

![First screen: tell MedSahayak what you need, in your own words](docs/img/home.png)
![After your first message: the three options, with the best one suggested](docs/img/options.png)
![Same medicine, lower price: your brand vs Jan Aushadhi vs the cheapest same-salt brand](docs/img/prices.png)
![A prescription in the chat: medicine cards with blister strips, safety alerts and the "Why was it given?" summary](docs/img/results_alerts.png)
![Cheaper options for a whole prescription](docs/img/prices_rx.png)
![More info page: everything about one medicine](docs/img/more_info.png)
![Privacy check: personal details are blacked out before anything is sent](docs/img/privacy_preview.png)

## What it does

| Feature | How it works | Why it is safe |
|---|---|---|
| **0. Chat agent** | You type, speak (🎤) or send a photo. A Gemini **agent** chats, answers general health questions in plain words, and decides which of 11 tools to call: `read_photo`, `find_medicine`, `medicine_details`, `find_cheaper_options`, `check_together`, `explain_why_given`, `explain_dose`, `ask_for_photo` (opens the camera), `show_options`, `my_saved_medicines`, `show_emergency_help`. "How I worked this out" shows every step | Facts about specific medicines come from tools; every reply is checked in code and rewritten or replaced if it invents a medicine amount/schedule or says "stop taking it"; works without AI too |
| **Use-case first** | The first screen only asks "What do you need help with today?". After your answer, three big options appear (read a prescription / look up a medicine / find cheaper options) with the best one marked *Suggested* | Nothing is sent until you choose; the privacy check runs before any photo leaves the device |
| **Commands** | "read prescription", "parchi padho", "पर्ची पढ़ो", "medicine name", "cheaper options for Telma 40", "jan aushadhi", "menu"… are recognised by rules in EN/HI/MR/Hinglish and act instantly (open the camera, ask for a name, show prices) | No AI needed, so they also work offline |
| **★ Same medicine, lower price** | Same salt + same strength + same form: other brands from the 2.5 lakh list (sorted by price per tablet) and **Jan Aushadhi** generics with their government MRP and the % saved. After a prescription: one tap compares all its medicines. An exact Jan Aushadhi match shows its official drug code: one tap copies the medicine's name and opens the official price list, where pasting it shows just that medicine | A colour shows how good the Jan Aushadhi match is: **green** = exact (same salts, strength and form), **yellow** = close (different strength, form or slow-release type: ask the chemist), **red** = not in the list. Only green is offered as a swap; thyroid/epilepsy/blood-thinner-type medicines get a "only with your doctor" warning; old prices are labelled |
| **★ Why was it given?** | After a prescription is read, the AI reasons over what the doctor wrote and the checked facts, across all the medicines together | Every reason is labelled *written on prescription*, *likely* or *not sure*, and ends with "only your doctor can confirm" |
| **1. Prescription reader** | A vision AI (Gemini) copies every medicine line: name, strength, dose, frequency, duration, instructions | It must *copy, never guess*. Anything unreadable is shown as "could not read — ask your pharmacist" |
| **2. What is this tablet? (core)** | The brand is matched against **2.5 lakh Indian medicines** (brand → active ingredient/"salt") | Identification comes from data, not AI memory; misspellings are shown as "likely — please confirm"; unknown names are "not verified" |
| **3. What it is used for** | Plain-language facts we checked against **NHS, MedlinePlus and NIH** pages, with links | The AI may only re-phrase these facts. For an ingredient we have no checked facts for (also inside combinations), a short **AI summary** marked "AI" says what it is and what it's for. Every medicine card has a **Side effects** drop-down: checked side effects in your language, plus a short AI list for unchecked ingredients. Any AI line with a dose, how often to take it or "stop/start" advice is dropped in code |
| **4. How to take it** | Codes like `1-0-1`, `BD`, `TDS`, `HS`, `SOS`, `AC/PC`, `x 5 days`, `5/7` are decoded by **fixed rules** | Hindi/Marathi dose sentences come from templates; the AI never translates a dose |
| **5. Your language + voice** | English / हिंदी / मराठी, 🔊 Listen | Numbers are checked to match in all languages |
| **6. Safety checks** | Same ingredient twice (e.g. Dolo 650 + Combiflam), same type twice, daily paracetamol total, methotrexate written as daily, thyroid–calcium spacing, danger-sign questions (112 / Tele-MANAS 14416) | Rule-based, so they work even when the AI is off |
| **7. History (opt-in)** | Saves past medicines *in your browser only*, and checks new medicines against them | Off by default. No photos and no names are saved |

## Run it on a Mac

**In PyCharm:** the first time, open the **Terminal** tab at the bottom of PyCharm and run `bash run.command`. It downloads
Python 3.12 and the packages into `.venv312` (a few minutes, once), then starts the app and opens http://127.0.0.1:7860.
To use PyCharm's green ▶ button after that: click the interpreter name in the bottom-right corner → **Add New Interpreter →
Add Local Interpreter → Select existing** → pick `.venv312/bin/python` inside the project folder → **OK**. Then open `app.py` and press ▶.
Stop the app with the red ■ (or Ctrl+C in the Terminal).

**Without PyCharm:** double-click `run.command` in Finder. It does the same thing.

**Add your free Gemini key** (needed to read photos): get one at https://aistudio.google.com/apikey, open `.env`, paste it
after `GEMINI_API_KEY=`, save, and start the app again.

**Optional, automatic hiding of names on photos:** `brew install tesseract tesseract-lang`. Without it, the top of the page
is covered and you paint over anything else yourself.

Manual setup on any computer (Python 3.11+):
```bash
git clone https://github.com/arnavwad/MedSahayak.git && cd MedSahayak
python3.12 -m venv .venv312 && source .venv312/bin/activate   # Windows: .venv312\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # then paste your free Gemini key after GEMINI_API_KEY=
python app.py                       # opens http://127.0.0.1:7860
```

**No key yet?** The app still runs. Typing a medicine name works fully, and the bundled synthetic sample prescriptions
work from saved readings (labelled "Demo mode").

**Most private option:** if you have [Ollama](https://ollama.com), run `ollama pull gemma3:4b`, then set `LLM_PROVIDER=ollama`
in `.env`. Everything then stays on your laptop (it's slower, and handwriting reading is weaker than Gemini).

### Why it is fast
- The page is plain HTML, CSS and JavaScript (about 30 KB compressed), with fonts stored locally. No framework to load.
- Name search and suggestions come from a local index of 2.5 lakh medicines: answers in milliseconds, no AI call.
- English, Hindi and Marathi are computed together, so switching language needs no server call.
- The chat streams each step as it happens, so you see progress at once; medicine cards appear as soon as a tool finds them.
- Extra AI wording on the **More info** page is fetched only when you open it.
- Gemini runs with a low "thinking" level. The fastest model comes first (`gemini-3.1-flash-lite`), with three backups
  (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`). A model that is missing or slower than 20 s (40 s for
  photos) is skipped at once, and every part of the app remembers it. When Google says a model is busy ("503 high demand"),
  the next model answers instead; if all of them are busy, the app waits 2 s, then 4 s, and tries again.
  The model that answered last is asked first next time. One message never waits more than about 30 s for Google
  (a photo, 60 s): after that the built-in rules helper answers, or the app says "AI is busy, try again".
- Big phone photos are shrunk to 1600 px in the browser before upload (about 12 times smaller, and the GPS location never
  leaves the phone), and the server reads big JPEGs at reduced size. That keeps a photo well inside the 512 MB memory of
  Render's free plan (in testing, a full 12-megapixel photo went over it).
- The text reader that finds personal details (Tesseract) runs on one thread. On Render's free plan its extra threads
  made hiding details take about 60 s instead of about 10 s; one thread finds exactly the same words.
- A photo is read straight away (no AI round trip to decide what to do). The medicine cards appear as soon as it is read;
  then one AI call writes the reply while a second one explains "why it was given", at the same time.
- Medicine names in a question are looked up before the AI starts, so the card shows at once and the AI needs one round less.
- Every answer shows how long it took, and "How I worked this out" shows the time of each step.
- Switching language changes everything on screen: rule-written replies come in all three languages, earlier AI replies
  are translated once (numbers are checked to stay the same), and new replies always use the language you picked.
  🔊 Listen (or saying/typing "सुनो", "ऐका", "read it aloud") reads exactly what is on screen, with your device's voice
  when it has one (instant), otherwise Google's free voice.
- Several medicines show as one short row each (tap for details), and a new answer starts at the top of the screen,
  so there is little scrolling.

### Things beginners trip over
- **PyCharm says "No Python interpreter configured"** → choose *Add Interpreter → Select existing →
  `.venv312/bin/python` in the project folder* (it exists after the first `bash run.command`).
- **"Tesseract not found"** → `brew install tesseract tesseract-lang`. Without it, automatic hiding is off; you can still paint over details by hand.
- **`429 RESOURCE_EXHAUSTED`** → you hit the free-tier rate limit. Wait a minute, or add a free `GROQ_API_KEY` as a backup.
- **"model not found"** → Google renames models sometimes. Put current names in `GEMINI_MODELS` (see https://ai.google.dev/gemini-api/docs/models).
- **Port 7860 is busy** → the app picks the next free port and prints the address.
- **Is the AI really answering?** → open `logs/status.json` (written by the app; no personal data): `checks.agent.state`
  should be `ok` with the model name. Each chat turn adds a line under `runs` (`path: ai` = Gemini answered, `rules` =
  the offline helper). The Run window also prints `Chat AI check: OK`.
- **Never commit `.env`** — it holds your key. It is already in `.gitignore`.

## Tests and evaluation (Stage 5)

```bash
pip install -r requirements-dev.txt
pytest -q                          # 136 tests: dose codes, identification, privacy, red flags, guardrails, web API, the agent
python eval/run_eval.py            # 10 scored test cases → eval/report.md (offline)
python eval/run_eval.py --live     # same, but your AI really reads the sample photos (needs a key)
```
All test data is synthetic: the sample prescriptions in `samples/` are generated by `scripts/make_samples.py` and watermarked.

## Deploy free with a public link (Hugging Face Spaces)

1. Create a free account at https://huggingface.co → **New Space** → SDK **Docker** (blank) → hardware **CPU basic (free)** → name it `rxsaathi`.
2. Upload this folder (everything except `.env`, `.venv312` and `.idea`). Either drag-and-drop in *Files → Add file → Upload files*, or:
   ```bash
   git clone https://huggingface.co/spaces/<your-username>/rxsaathi hf-space
   cp -R app.py web rxsaathi data samples assets scripts eval docs requirements.txt Dockerfile README.md hf-space/
   cd hf-space && git add . && git commit -m "MedSahayak" && git push
   ```
   (The YAML block at the top of this README tells the Space to build the `Dockerfile`, which also installs Tesseract.)
3. In the Space: **Settings → Variables and secrets** → add the secret `GEMINI_API_KEY`.
4. Wait for the build (about 3–5 min). Your public demo link is `https://huggingface.co/spaces/<your-username>/rxsaathi`.

Other hosts (Render, Railway): use the same `Dockerfile` (port 7860).
**Tip for the demo:** also record a backup video, because venue Wi-Fi fails.

## How it works

```mermaid
flowchart TD
  U["You: a question (typed or spoken), or a photo"] --> R{"Danger words? (rules, EN/HI/MR)"}
  R -->|yes| E["112 / Tele-MANAS card, no AI"]
  R -->|no| C{"A simple command? (rules)"}
  C -->|yes| K["Act at once: open camera, ask for a name, show prices"]
  C -->|no| P["Privacy shield on the device: strip EXIF, black out names, phones, IDs; you check and paint more"]
  P --> A["AI agent (Gemini) chats and decides which tools to call"]
  A --> T1["read_photo: vision AI copies each line"]
  A --> T2["find_medicine: 2.5 lakh Indian medicines (brand → ingredient)"]
  A --> T3["medicine_details: checked facts (NHS / MedlinePlus / NIH)"]
  A --> T4["check_together: same ingredient twice, totals, weekly-only, risky pairs"]
  A --> T5["explain_why_given: AI reasons over the written complaint + facts"]
  A --> T6["explain_dose: fixed rules for 1-0-1, BD, TDS, HS, SOS"]
  A --> T7["find_cheaper_options: same-salt brands + Jan Aushadhi MRP"]
  A --> T8["ask_for_photo / show_options: act in the app"]
  T1 --> T2
  T1 & T2 & T3 & T4 & T5 & T6 & T7 & T8 --> A
  A --> G{"Reply check in code: invented doses? 'stop taking'?"}
  G -->|fails| F["Agent rewrites once, else a checked reply is used"]
  G -->|ok| O["Answer + medicine cards + Why was it given? + 🔊"]
  F --> O
  A -. "AI off / down" .-> H["Rule-based helper uses the same tools"]
  H --> O
```
```
MedSahayak/
├── app.py                 fast web server (FastAPI): a small JSON API + serves web/
├── web/                   the page: index.html, app.css, app.js (plain JavaScript), fonts/
├── rxsaathi/              the Python package (its code name is still rxsaathi)
│   ├── agent.py           the chat agent: tools, commands, loop, reply checks, rule-based fallback
│   ├── alternatives.py    same salt, lower price: other brands + Jan Aushadhi matches
│   ├── jan_aushadhi.py    keeps the Jan Aushadhi price list up to date (weekly, optional)
│   ├── diag.py            logs/status.json: is the AI key working? (no user data)
│   ├── config.py          settings from .env
│   ├── privacy.py         EXIF strip, OCR-based blackout, text redaction
│   ├── llm.py             Gemini / Groq / Ollama with fallback, JSON-only
│   ├── prompts.py         "copy, never guess" + "only these facts" prompts
│   ├── schemas.py         structured outputs (Pydantic)
│   ├── reader.py          image reading + demo cache (perceptual fingerprint)
│   ├── sig.py             dose-code decoder (rules)
│   ├── identify.py        brand → ingredients (2.5 lakh-product database)
│   ├── knowledge.py       checked facts + optional openFDA labels
│   ├── safety.py          red flags, duplicates, totals, guardrails
│   ├── i18n.py            English / हिंदी / मराठी text + dose templates
│   ├── pipeline.py        the engine
│   ├── history.py         opt-in on-device history
│   └── tts.py             voice
├── data/                  medicines.parquet, drug_kb.json, demo_cache.json, jan_aushadhi.json
├── samples/               SYNTHETIC prescriptions + ground truth
├── scripts/               check_setup, prepare_medicine_db, make_samples, _kb_source
├── run.command            one-click start on a Mac (double-click, or `bash run.command`)
├── tests/  eval/          136 tests (unit, API, agent with a scripted AI), 10-case evaluation
└── docs/                  PLAN, RESPONSIBLE_AI, PITCH
```

## Data, sources and licences
- **Indian Medicine Dataset**: https://github.com/junioralive/Indian-Medicine-Dataset (MIT licence, © 2024 JuniorAlive; licence text in `data/LICENSE-Indian-Medicine-Dataset.txt`). 253,973 products, 252,473 after cleaning. Used for brand → ingredient, and its prices (about 2022–23) as **reference prices only**, always labelled "may have changed". See `data/README_DATA.md`.
- **Jan Aushadhi prices**: the PMBJP product list of the Bureau of Pharma PSUs of India (2,110 medicines), as republished with MRPs at sarkariyojana.com. `data/jan_aushadhi.json` holds 131 common medicines so it works offline; with internet the app downloads the full list once a week into `data/runtime/` (switch off with `JA_AUTO_UPDATE=0`). Kendra finder: janaushadhi.gov.in.
- **Medicine facts**: re-written in plain words from NHS (UK), MedlinePlus (US NLM) and NIH Office of Dietary Supplements pages. Every card links its source. Checked on 5 Dec 2026.
- **Optional**: official US FDA drug labels via openFDA (public domain), for ingredients not in our checked list.
- **Fonts**: Anek Devanagari by Ek Type for the interface (SIL Open Font License, `web/fonts/OFL.txt`); Kalam and Noto Sans Devanagari (OFL) for the synthetic samples.
- **Helplines**: 112 (emergency), Tele-MANAS 14416 / 1-800-891-4416 (mental health, free, 24×7).

## Limits (please read)
MedSahayak explains; it does not diagnose or advise treatment. Handwriting can be misread. The open medicine dataset can contain
errors and gaps (especially new brands and some combinations). Checked facts currently cover 24 common ingredients; for others the
app says it doesn't know. It does not check all drug interactions. Brand prices are old reference prices and the Jan Aushadhi
list can change; the price on the pack decides. Always confirm with your doctor or pharmacist, especially before switching brands.
More in [`docs/RESPONSIBLE_AI.md`](docs/RESPONSIBLE_AI.md).
