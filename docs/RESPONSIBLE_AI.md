# Stage 4 — Responsible AI (built into the code)

## 1. Privacy — redact first, store nothing
| Measure | Where in code |
|---|---|
| Photo metadata (EXIF, including GPS location) dropped by copying pixels only | `privacy.load_clean_image` |
| Local OCR (Tesseract) finds printed **names, phone numbers, emails, Aadhaar/ABHA/PAN-style IDs, registration numbers, doctor and address lines** → blacked out *before* any AI call | `privacy.find_pii_boxes`, `redact_image` |
| Value next to "Name:/Patient:/Mobile:" labels is hidden even when the handwriting can't be read | `NAME_LABEL` rule |
| "Check what will be sent" preview + paint tool before a photo goes into the chat | `web/app.js` (photo sheet), `/api/prepare` |
| Typed text masked (phone, IDs, "my name is…") before it reaches an AI | `privacy.redact_text` |
| AI told to never output personal data; output re-masked (defence in depth) | `prompts.READ_SYSTEM`, `reader.sanitize` |
| No database, no server-side logs of content; uploaded photos are processed in memory and never written to disk; voice files are deleted as soon as they are sent | `app.py` (`_image_from_upload`, `/api/speak`) |
| History is **opt-in** (off by default), stored only in the user's own browser (localStorage), no photos or names, one-tap delete | `history.py`, `web/app.js` |
| Fully local mode: `LLM_PROVIDER=ollama` | `llm.build_providers` |

> ⚠️ Google states that content sent on the Gemini API **free tier** may be used to improve its products
> (https://ai.google.dev/gemini-api/docs/pricing). That is why redaction happens first, and why the demo uses synthetic samples only.
> A real deployment should use a paid tier (no training on data), or the local Ollama mode, with consent under India's
> Digital Personal Data Protection Act, 2023.

## 2. Grounding — facts from trusted sources, or "I don't know"
- **Identity** (which tablet) comes from a database of 2.5 lakh Indian products, never from the AI. Misspellings get "likely — please confirm"; unknown names get "not verified".
- **"Used for", warnings and side effects** come from `data/drug_kb.json`. These are 24 fact cards rewritten from NHS, MedlinePlus (US NLM) and NIH ODS pages, and every card shows its links.
- For other ingredients, the official **US FDA label** (openFDA, public domain) is used if available and labelled as such. Otherwise the card says *"We don't have checked information about this ingredient yet, so we won't guess."*
- The AI may only **re-phrase** given facts (`prompts.EXPLAIN_SYSTEM`). A validator (`safety.ai_text_is_safe`) rejects any AI sentence that adds a number not in the facts, or says "stop taking / double / increase the dose" (EN/HI/MR). Rejected text is replaced by the checked facts.
- **"Why was it given?"** is reasoned by the AI only from (a) the complaint written on the prescription and (b) the checked facts
  of each medicine, and every reason carries a label: **Written on prescription**, **Likely reason** or **Not sure**. The card always
  ends with "Only your doctor can confirm". Each AI reason passes the same validator; a failed reason falls back to the checked
  "generally used for" fact. A reason cannot be labelled "written" when nothing is written (`pipeline.Engine.why_given`).
- The Q&A tab answers only from the facts, and returns "I don't know — ask your pharmacist" when they don't cover the question.

## 2b. The chat agent — the AI decides, the code keeps it safe
The chat is an **agent**: Gemini talks with the user, answers general health questions in plain words, and chooses tools —
`read_photo`, `find_medicine`, `medicine_details`, `find_cheaper_options`, `check_together`, `explain_why_given`,
`explain_dose`, `ask_for_photo`, `show_options`, `my_saved_medicines`, `show_emergency_help` (`rxsaathi/agent.py`).
Simple commands ("read prescription", "पर्ची पढ़ो", "cheaper options for Telma 40") are handled by rules first, so they act
instantly and work offline.
| Guardrail | How it works | Where |
|---|---|---|
| Facts about specific medicines from tools | For a named medicine the agent must use the tools (checked data with references) first; general explanations (what a test or condition means, how a type of medicine works) may come from the model, never a diagnosis | `prompts.AGENT_SYSTEM`, `agent._Turn` |
| Danger words before any AI | Rules catch emergencies and self-harm in EN/HI/MR/Hinglish and answer instantly with 112 / Tele-MANAS; the AI never sees those messages | `agent.Agent.run`, `safety.detect_red_flags` |
| Second safety net | The AI can also call `show_emergency_help` for danger it recognises in other words | `agent.TOOL_SPECS` |
| Output check + self-correction | Each reply is checked in code: no medicine amount or schedule ("2 tablets", "500 mg", "3 times", "every 6 hours") that the prescription/tools or the user did not give, no "stop taking / skip the dose / double the dose" (negation-aware). If it fails, the agent is told why and rewrites once; if it fails again, a rule-written reply is shown. Ordinary numbers (a normal BP of 120/80, a price) are allowed | `safety.agent_text_is_safe`, `agent._checked` |
| Cheaper medicines, carefully | A green / yellow / red light (with an icon and words, not colour alone) shows exact match / close match that the chemist must check / not in the Jan Aushadhi list. Only *exact* matches (same salts, same strength of each, same form, same release type) are offered; other strengths are shown as "not the same, don't switch on your own"; thyroid, epilepsy, blood-thinner, lithium, transplant-type medicines get "change the brand only if your doctor agrees"; every card says "ask your doctor or pharmacist before switching"; old brand prices are labelled | `alternatives.py`, `NARROW` |
| Doses never generated | Dose sentences come from fixed templates (`explain_dose`, card text); the agent must quote them | `sig.py`, `i18n.schedule_text` |
| Bounded autonomy | At most 6 tool rounds per message; tools are read-only (no ordering, no messaging, no payments); the only app actions are opening the camera picker and showing the option buttons, and the user still chooses | `agent.MAX_STEPS` |
| Health report without user data | `logs/status.json` records whether the AI key works and which path answered each turn (AI or rules), never the message, photo, medicine names or the key | `diag.py` |
| Transparent | Every answer has "How I worked this out" listing each tool step, and says whether it came from the AI agent or the checked data | `web/app.js` |
| Works without AI | If the key is missing, the internet drops or the AI fails, a rule-based helper answers from the same tools (labelled "AI not used") | `agent.Agent._rules` |
| Memory limits | The conversation is kept in server memory for at most 30 minutes (erased on "New chat"), never written to disk; photos are dropped after the message that brought them | `agent.Sessions`, `agent.Agent.run` |

## 3. Never guess — visible uncertainty
- Reading prompt: unreadable fields → `null` + `unclear_fields`; guesses only in `possible_reading` and shown as "Possible reading (not confirmed)".
- Every card has a confidence chip: **✓ verified** (exact database match / printed composition), **? likely — please confirm** (fuzzy match, brand family), **✗ not verified**.
- Dose codes that the rules can't decode are listed as "could not read". Contradictions (e.g. `1-1-1` + `BD`) raise an alert. A missing duration is stated ("how long is not written — ask your doctor").
- Demo-mode results are labelled "saved reading of a synthetic sample".

## 4. Danger signs → urgent-help card (no AI answer)
`safety.detect_red_flags` (rules, English + Hinglish + Hindi + Marathi) runs on everything the user types, before any AI.
The AI also has to flag emergencies as a second layer.

| Category | Message (all 3 languages) |
|---|---|
| Chest pain, stroke signs (face drooping, arm weakness, slurred speech), severe breathing difficulty, swelling of face/lips/throat, overdose or a child swallowing medicine, vomiting blood/black stools, fainting/seizure | **Call 112 now** (tap-to-call link) |
| Suicidal thoughts / self-harm | Warm message + **Tele-MANAS 14416 or 1-800-891-4416** (free, 24×7, regional languages) + 112 if in immediate danger |

## 5. Medicine safety rules (no AI) and their sources
| Rule | Source |
|---|---|
| Same ingredient in two medicines (e.g. paracetamol in Dolo 650 + Combiflam), across prescriptions and history | dataset composition |
| Two medicines of the same type (2 NSAIDs, 2 PPIs, 2 antihistamines, 2 statins…) | KB class |
| Daily paracetamol total vs adult maximum 4,000 mg | NHS — paracetamol for adults |
| Daily vitamin D total vs adult upper limit 4,000 IU | NIH ODS — vitamin D |
| Methotrexate written as daily (normally once a week) → urgent | NHS — methotrexate |
| Thyroid tablet + calcium → keep 4 h apart | NIH ODS — calcium |
| NSAID + low-dose aspirin → bleeding risk | NHS — low-dose aspirin |
| NSAID + telmisartan → interaction | MedlinePlus — telmisartan |
| Omeprazole + clopidogrel → interaction | NHS — omeprazole |
| High-risk medicines (warfarin, insulin, opioids, lithium…) → double-check dose | general medication-safety practice |

All alerts say *ask your doctor or pharmacist*. None tells the user to stop a medicine.

## 6. Framing, tone and accessibility
- A persistent banner in all 3 languages: *for understanding only, not a diagnosis; don't start, stop or change any medicine because of this app.*
- Short, warm sentences written for an elderly reader. Large font (17 px), high-contrast cards, icons plus text, and a voice read-out.
- Dose shown three ways: icons (☀️ 1 · 🌤️ 0 · 🌙 1), a sentence, and the original code as written.
- Children: if syrups/drops are present, a note says children's doses depend on age and weight. The app never calculates doses.

## 7. Bias and limitations (be upfront with judges)
- **Handwriting**: reading quality varies with handwriting, camera, lighting and script. Regional-script prescriptions are less tested. Mitigation: unclear flags, database cross-check, user confirmation.
- **Data coverage**: the open dataset (~2022–23) misses newer brands and has occasional errors. Some 2-ingredient entries may be truncated combinations. Rural or small-company brands are likely under-represented.
- **Source bias**: the fact cards come from UK/US sources. Indian-approved uses, strengths and common combinations (e.g. aceclofenac, nimesulide, serratiopeptidase) are not covered yet, so the app says "I don't know" for those. This is safe but less helpful.
- **Language quality**: English > Hindi > Marathi for AI text. The core facts and dose sentences are pre-written templates; they still need native-speaker and pharmacist review.
- **Digital divide**: needs a smartphone, a camera and (for AI) internet. Offline mode only covers typed names and the samples.
- **Not covered**: full drug-interaction checking, allergies, pregnancy-specific advice, paediatric dosing, lab reports.
- **Evaluation**: the 10 bundled cases are synthetic and were written by the builders, so 100% offline is not proof. Add a blind set made by people who didn't write the code, and report live reading accuracy.
- **Before real use**: clinical/pharmacist validation, a privacy impact assessment, DPDP Act consent flows, and a check of whether Indian medical-device software rules apply.
