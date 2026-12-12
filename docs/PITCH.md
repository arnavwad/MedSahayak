# Stage 6 — Pitch kit

## 5-slide outline
**Slide 1 — The problem: the most important paper in healthcare is the hardest to read**
- Persona: *Ramesh-kaka, 67, Pune.* Two prescriptions from two doctors this week. English shorthand (`1-0-1`, `BBF`, `HS`). His daughter lives in Bengaluru.
- An Indian primary-care visit lasts about **2 minutes** (BMJ Open 2017 review of 67 countries).
- Patients forget **40–80%** of what they're told almost immediately (Kessels, J R Soc Med 2003).
- About **half of older Indians** take multiple medicines (meta-analysis, Front. Pharmacol. 2021).
- Paracetamol alone is sold under **800+ brand names**, so it's easy to take the same medicine twice without knowing.

**Slide 2 — MedSahayak: a medicine helper you can just talk to**
- It starts by asking **"What do you need help with today?"**, then offers three options: **read a prescription**, **look
  up a medicine**, **find the same medicine cheaper** (same-salt brands + **Jan Aushadhi**, e.g. Telma 40: ₹8.20 → ₹1.24
  per tablet, 85% less).
- Chat in **English / हिंदी / मराठी** (type, speak or send a photo) → each tablet: *what it is · what it's for · how to take it
  as written* + a **"Why was it given?"** summary with each reason marked *written on prescription* or *likely*.
- Catches **the same medicine from two doctors**, keeps an optional history on the phone, and never guesses.
- (Screenshot: chat with medicine cards, blister strip and the "Why was it given?" card)

**Slide 3 — How it works: an AI agent with safe tools**
- The LLM is the brain: it reads the message, **decides which tools to call** (read the photo · find each medicine in
  2.5 lakh Indian products · checked facts from NHS/MedlinePlus/NIH · check medicines together · decode doses · explain why
  given), then writes the answer. Three LLM roles: vision reader, agent, and "why" reasoner.
- "AI decides and explains; data and rules hold the facts, doses and alarms." Open "How I worked this out" to see every step.

**Slide 4 — Responsible by design**
- Personal details blacked out *on the device* before AI; nothing stored; history opt-in and in the user's browser only.
- Facts with sources; for ingredients we haven't checked, a short AI summary marked "AI", never with doses. Unreadable = "ask your pharmacist". **Every agent reply is checked in code**: a new
  number or "stop taking" makes the agent rewrite, or a checked answer replaces it. Works even if the AI is down.
- Danger signs → **112**; distress → **Tele-MANAS 14416**. Tested in English, Hinglish, Hindi and Marathi.

**Slide 5 — Proof and what's next**
- Evaluation table from `eval/report.md`. Show **live** numbers (`--live`) next to offline ones, honestly.
- Next: pharmacist-reviewed facts for the top 200 Indian molecules · nearest Jan Aushadhi Kendra on a map · WhatsApp bot · ABHA-linked records with consent · pilot with a pharmacy college / PHC.
- Ask: "Every tablet, explained — safely."

## 3-minute live demo script
| Time | Do | Say |
|---|---|---|
| 0:00–0:15 | Title slide | "Ramesh-kaka got two prescriptions this week from two doctors. Can you tell what each tablet is for? Neither can he." |
| 0:15–0:45 | Type the use case: `My father got a new prescription and we can't read it` → the three options appear (*Suggested: Read a prescription*) → tap it → sample 1 → drag over one more line → **Send** | "It first asks what I need, then suggests the right option. Before anything leaves the laptop, names and phone numbers are blacked out, and I can hide more. Now watch the agent work: it reads the photo, looks up each tablet in 2.5 lakh Indian medicines, and checks the facts." (point at the live steps) |
| 0:45–1:15 | Scroll: cards with blister strips → **Why was it given?** card → switch to **मराठी** | "Each tablet: what it is, what it's for, morning-afternoon-night as written. And *why* it was given: written on the prescription, or likely, never stated as fact. The dose sentence comes from fixed rules, so translation can't change a number." |
| 1:15–1:40 | Send sample 2 (second doctor) | "Second doctor, same patient. 🛑 Paracetamol twice, pantoprazole twice. The agent decided on its own to check both prescriptions together." |
| 1:40–2:05 | Tap **Cheaper options for these medicines** → open one row | "The same medicine for less: same salt, same strength, same form. Jan Aushadhi has Telma 40's salt at ₹1.24 instead of ₹8.20. Thyroid medicine gets a red 'only with your doctor' warning: we never push a risky switch." |
| 2:05–2:20 | Type `can I take Combiflam on an empty stomach?` (or 🎤 in Hindi), then open **How I worked this out** | "It's a real LLM: plain questions in any language. Every step is visible, and every reply is checked in code: it can never invent a dose." |
| 2:20–2:35 | Type `my father has chest pain` | "Danger words never reach the AI: rules show 112 at once. Distress brings up Tele-MANAS 14416." |
| 2:35–2:45 | Tap **More info** on a card | "Everything about one medicine on its own page, with sources." |
| 2:45–3:00 | Slide 5 | "An AI agent, 137 automated tests, free to run, works on a phone. MedSahayak: every tablet, explained — safely." |

**Backups:** (1) No Wi-Fi → the chat switches to the rule-based helper by itself: samples still work in labelled demo mode, and medicine names work fully. (2) Keep a 3-minute screen recording. (3) Keep the public HF Space link open in a second tab.

## 10 toughest judge questions (with answers)
1. **"Isn't this just ChatGPT with a camera?"**
   No. It is an agent with tools, and the tools hold the truth. The LLM decides *what to do* (read the photo, look up each
   tablet, check them together, explain why they were given) and explains in plain words. *Which* tablet it is comes from a
   2.5-lakh Indian product database, *what it's for* from checked NHS/MedlinePlus facts with links, doses from fixed rules,
   alerts from rules. Open "How I worked this out" to show the tool calls. Show TC02 and TC07.
2. **"What if the handwriting is misread?"**
   Then the result fails safe. Unreadable fields come back null, and fuzzy matches show "likely — please confirm". A made-up or misread name usually isn't in the database, so it shows "not verified". The strength is cross-checked against the product. Run `eval --live` to measure, and report the number.
3. **"You're sending prescriptions to Google?"**
   Only after on-device redaction, which the user sees and can extend, and with metadata stripped. Nothing is stored on our side; history is opt-in and stays in the user's browser. For production: a paid tier with no training on data, or the fully local Ollama mode we already support, plus DPDP Act consent.
4. **"Who verified the medical content?"**
   Every fact is paraphrased from NHS, MedlinePlus or NIH, with links on every card. The AI can't add facts, because new numbers or advice are filtered out. Honest gap: it needs Indian pharmacist review. That is our first next step, with a pharmacy college.
5. **"Doesn't 'why was it given' amount to diagnosing?"**
   No. Each reason is labelled: *written on prescription* (the doctor wrote "c/o fever" and the medicine is for fever), *likely*
   (inferred only from the checked facts, e.g. a stomach-protecting medicine given with a painkiller), or *not sure*. It never
   says the patient has a disease, and every card ends with "only your doctor can confirm".
6. **"Could an alert make someone stop an important medicine?"**
   Every alert says to ask the doctor or pharmacist before the next dose. None says stop. The disclaimer says don't start, stop or change anything because of the app, and the guardrails block "stop taking" text from the AI.
7. **"100% on your tests sounds too good."**
   Correct, and we say so. Offline mode uses saved readings of our own synthetic samples, so it tests everything *after* reading. Our live reading score is ___%. Next we'll add a blind test set written by people outside the team.
8. **"What stops the agent from going off the rails?"**
   Code, not just a prompt. Danger words are answered by rules before the AI sees them. The agent's tools are read-only and
   capped at 6 rounds. Every reply is checked: a new number or "stop taking" makes it rewrite, then a checked answer replaces
   it. If the AI is down, a rule-based helper answers from the same tools. 137 automated tests cover this with a scripted AI.
9. **"How does this scale, and who pays?"**
   Patients use it free. Hospitals and pharmacies can use it for discharge and dispensing counselling. NGOs and ASHA programmes can use it in the field. It runs on free or cheap Flash-Lite models or locally. Jan Aushadhi integration makes the savings real for families.

10. **"Isn't suggesting cheaper medicines risky?"**
   We only show a swap when the salt, the strength of each salt, the form and the release type are all identical, which is
   what "same medicine" means for a pharmacist. A different strength is listed as "not the same, don't switch on your own".
   Medicines where small brand differences matter (thyroid, epilepsy, blood thinners, lithium, transplant drugs) get a red
   "only if your doctor agrees" line. Every card says to ask the doctor or pharmacist first, and old brand prices are
   labelled as such. Jan Aushadhi prices are the government MRPs (PMBJP list).

### Sources for the numbers on slide 1
- BMJ Open 2017 review of consultation length in 67 countries (India ≈ 2 min), reported by PTI: https://business-standard.com/amp/article/pti-stories/doctors-in-india-see-patients-for-just-two-minutes-study-117110900495_1.html
- Kessels RPC. Patients' memory for medical information. J R Soc Med 2003: https://pmc.ncbi.nlm.nih.gov/articles/PMC539473
- Polypharmacy in older Indian adults, systematic review and meta-analysis (2021): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8173298/
- Paracetamol: 368 companies, 800+ brands: https://www.onmanorama.com/lifestyle/health/2017/06/26/everyday-health-generic-prescription.amp.html
- CDSCO consultation on reused brand names (July 2026): https://spicyip.com/wp-content/uploads/2026/07/Comments_Brand-Name-Extension_CDSCO-1.pdf
- Tele-MANAS 14416: https://jipmer.edu.in/Tele-MANAS
