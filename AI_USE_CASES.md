# Flatty: where the prototype uses AI

Flatty helps international students find a flat in Bern. This file lists every place where the prototype uses AI, how each one works and how far it is, with links to the code. The paper describes the design and the evaluation ([paper/flatty-paper.html](paper/flatty-paper.html), sections 4.5–4.6, 5 and 6); setup and API details are in [backend/README.md](backend/README.md).

## Overview

| # | Use case | What the student sees | How it works | Language model? | State |
|---|---|---|---|---|---|
| 1 | Reply likelihood | "Reply likely" or "Reply unlikely" on every listing; the listing page adds the probability and the facts behind it, each marked + or − | Logistic model over 16 yes/no facts with hand-set weights | No (three facts come from use case 6) | Works and is the headline; nothing is learned from data yet |
| 2 | Fraud score | "Risk 27 %" and a list of warning signs | Trained text classifier plus hand-set listing signals | No | Works, trained mostly on hand-written examples |
| 3 | Listing title translation | German and French titles in English on every listing, the original underneath on the listing page; in the Chrome extension after each check | Glossary rules at once; a prompt to a local language model replaces them in the background and on request | Yes | Implemented, never evaluated |
| 4 | Application e-mail | "Apply" in the listing box (not for studentlodge, which is booked on its own site); "Apply" in the Chrome extension | A local language model writes the opening; fixed sentences for dates, tips, contact details and the viewing (`src/emailParts.ts`). The extension asks for the whole e-mail from the same prompt | Yes | Implemented; evaluated in `backend/experiments/` and rated by one landlord (E01) in its earlier, AI-only form |
| 5 | Listing summary | Removed from the web app on 2 December 2026 (`kind: "summary"` still exists in the API) | One prompt to a local language model | Yes | Not shown any more |
| 6 | Landlord wishes | "Who they're looking for" on the listing page, with the landlord's own words | A local language model reads the sentences about language, gender, age, occupation and smoking | Yes | Implemented |
| 7 | E-mail translation | "Update translation" after the student edits one language of the e-mail | A local language model rewrites the other language with the student's changes | Yes | Implemented; needs the local model (no template fallback) |

## 1. Reply likelihood

**Purpose.** Estimate how likely the landlord is to reply to this particular student, so the student can spend effort where it pays off.

**How it works** ([backend/app/ml/models.py](backend/app/ml/models.py), `QualityModel`; [backend/app/ml/features.py](backend/app/ml/features.py), `quality_features`). A logistic model over 16 yes/no facts about the listing and the student, each with a weight the team set by hand in [backend/rules.toml](backend/rules.toml) (`[reply.factors]`). Three of the facts come from the landlord's wishes (use case 6). Listing cards show only the level ("likely" from 50 %); the listing page adds the probability and every fact that applies, marked + (raises the chance) or − (lowers it). Since 1 December 2026 it no longer shows how much each fact counts. The page says that the weights are Flatty's own assumption.

**State.** Works on every stored and pasted listing and is the default sort order. Nothing is learned yet: `backend/data/labels/reply_labels.csv` is empty, and `train.py` replaces the hand-set weights only once it has 30 rows with both outcomes. Why the match score was replaced by the reply likelihood: paper, section 5.2.

## 2. Fraud score

**Purpose.** Warn the student about listings that look like scams. The score never hides a listing.

**How it works** ([backend/app/ml/models.py](backend/app/ml/models.py), [backend/app/ml/features.py](backend/app/ml/features.py), [backend/app/text.py](backend/app/text.py)). Two parts are added together:

1. **Text model.** A logistic regression on character patterns of the listing text plus red-flag phrase groups (deposit before viewing, no viewing or owner abroad, contact off the platform, risky payment channel, time pressure), in German, French, Italian and English.
2. **Listing signals.** Hand-set weights in [backend/rules.toml](backend/rules.toml) (`[risk.signals]`) for facts outside the text: rent far below similar listings, missing description, few photos, no street address, the same text reused elsewhere, agency or known non-profit provider.

The app shows which signals raised and which lowered the score.

**State.** Runs on every stored and pasted listing. The scam examples are hand-written (`app/ml/seed_data.py`), and no listings rated by experts exist yet (`backend/data/labels/risk_labels.csv` is empty), so the reported cross-validation (AUC 1.0) says nothing about real scams. The signal weights are learned from data only once 40 expert-rated listings exist.

## 3. Listing title translation

**Purpose.** Show a German or French listing title in English, so that a student who doesn't read the language can tell what the listing offers. Only the title is translated, not the description.

**How it works today.** Two parts: a glossary that needs no model, and one prompt to the local language model.

1. **Glossary** ([backend/app/translations.py](backend/app/translations.py), `translate_property_title`). Fixed rules, applied in order: fractions ("2 1/2" → "2.5"), Swiss abbreviations ("3.5-ZW", "Whg", "WG", "OG", "NK"), Swiss German phrases, compound words for kinds of home ("Altbauwohnung", "Attikawohnung"), then a word list. Bern place names are kept as they are. A title that contains English words and none of a list of German words counts as English and stays unchanged (`is_already_english`). French titles have their own phrase rules (added on 1 December 2026): they are translated only if every word is understood, otherwise they stay unchanged.
2. **Prompt** ([backend/app/llm.py](backend/app/llm.py), `_translate_title_llm`).

   | Setting | Value |
   |---|---|
   | Model | `qwen3:8b` through Ollama, on the local machine (`FLATTY_OLLAMA_MODEL`) |
   | Temperature | 0.1 |
   | Maximum output | 60 tokens |
   | Reasoning mode | off |
   | Time limit | 8 seconds |
   | Technique | One system prompt and the title as the user message, no examples (zero-shot) |

   - The system prompt gives the task (Swiss rental titles from German or French into natural, concise English), asks for the title only (one line, no quotes, no comments, no Markdown), lists nine term translations (for example "WG -> Shared flat", "Nachmieter gesucht -> Replacement tenant wanted", "befristet -> temporary"), and says to keep ten Bern neighbourhood names and the room numbers unchanged.
   - The answer is cleaned: reasoning tags, a leading "Translation:", "English:" or "Title:", and surrounding quotes are removed.
   - If the answer is empty, the model fails, or the answer is more than three times as long as the title, the glossary translation is used instead.

**Where it is used.**

| Where | What happens | Code |
|---|---|---|
| Search results and listing cards | The stored model translation if there is one, otherwise the glossary at once. A search never calls the model. | `quick_title` in `llm.py`, `card` in [backend/app/matching.py](backend/app/matching.py) |
| Background worker | After reading the landlords' wishes, translates stored listings that have no English title yet, one at a time (20 per round), and pauses while someone waits for the AI. The result is stored (`title_en`) and kept until the title changes. `FLATTY_LLM_WORKER=0` turns it off. | `best_title` in `llm.py`, [backend/app/llm_worker.py](backend/app/llm_worker.py) |
| `POST /api/translate-title` | `{title}` → `{title, originalTitle, engine}`: the model first, the glossary as fallback, remembered per title while the back-end runs. Called by the Chrome extension after each check ([extension/src/panel/Panel.tsx](extension/src/panel/Panel.tsx)). The web app has a client function for it (`translateTitle` in [src/api.ts](src/api.ts)) but doesn't call it. `POST /api/generate` with `kind: "title"` does the same. | `translate_title` in `llm.py`, [backend/app/main.py](backend/app/main.py) |

The listing page shows the English title with "Original German title: …" underneath.

**State.**

- Implemented. Without Ollama, every title comes from the glossary.
- One prompt version. The evaluation scripts in [backend/experiments/](backend/experiments/) cover the application e-mail, not the title translation; no evaluation of title translations is in the repository.
- `engine` in the answer of `/api/translate-title` is the model name whenever Ollama is reachable, even when the title came from the glossary fallback or was already English. A label that says "translated by the local AI" can therefore be wrong in those cases.
- `is_already_english` only knows German words, so a French title that contains an English word such as "studio" counts as English and is not sent to the model.

## 4. Application e-mail

**Purpose.** Draft a short application e-mail to the landlord from the student's profile, in English and German.

**How it works** ([backend/app/llm.py](backend/app/llm.py), `POST /api/generate` with `kind: "email"`).

| Setting | Value |
|---|---|
| Model | `qwen3:8b` through Ollama, on the local machine |
| Temperature | 0.2 |
| Maximum output | 500 tokens |
| Reasoning mode | off |
| Technique | One system prompt and one user message, no examples (zero-shot) |

- The web app asks only for the opening (`parts: "core"`: greeting, a paragraph about the applicant, closing) and adds fixed sentences for dates, tips, contact details and the viewing itself ([src/emailParts.ts](src/emailParts.ts)). The Chrome extension and `backend/experiments/` ask for the whole e-mail (`parts: "full"`).
- Both languages are written; the listing's language is shown first. The student can edit either version (use case 7).
- If Ollama is not running, a template is used, and the app says so.

**State.** Implemented in the web app and the extension. The prompt versions and their evaluation against a chatbot baseline are in [backend/experiments/](backend/experiments/) and the paper (sections 4.5, 4.6, 5.3 and 7.2).

## 5. Listing summary

Removed from the web app on 2 December 2026. `POST /api/generate` with `kind: "summary"` and its prompt (at most 90 words, only the facts given) are still in [backend/app/llm.py](backend/app/llm.py); nothing in the web app or the extension calls it.

## 6. Landlord wishes

**Purpose.** Show who the landlord is looking for, and let it count in the reply likelihood.

**How it works** ([backend/app/wishes.py](backend/app/wishes.py), instructions in [backend/rules.toml](backend/rules.toml), `[ai.wishes]`). Only sentences that mention one of the topics (language, gender, age, occupation or students, smoking) go to the local model, so a listing without one costs no call. Each wish must point to its sentence, and the model confirms it once more with a yes/no question about that sentence alone. Language and occupation wishes change the reply likelihood (use case 1); gender, age and smoking are shown but not scored, because they are not in the profile.

**State.** Implemented. Stored listings are read by a background worker ([backend/app/llm_worker.py](backend/app/llm_worker.py)), pasted ones at once.

## 7. E-mail translation

**Purpose.** After the student edits one language of the e-mail, bring the other language up to date with the same changes.

**How it works** ([backend/app/llm.py](backend/app/llm.py), `translate_email`; `POST /api/translate-email`). The local model rewrites the edited e-mail in the other language, keeping the student's changes and the listing's title. Without the local model there is no fallback: the endpoint answers 503 `ai_offline` and the app asks the student to edit the other version by hand.

**State.** Implemented in the web app and the Chrome extension.

## Not AI, although it may look like it

These parts are fixed rules. They should not be described as AI in the paper or the presentation.

| Part | How it works | File |
|---|---|---|
| Language detection | Counts common words per language | [backend/app/text.py](backend/app/text.py) |
| Type of home (room, studio, apartment, house) | Rules on title, rooms, size and kitchen | [backend/app/kinds.py](backend/app/kinds.py) |
| Reading a pasted listing | Regular expressions for price, rooms and size | [backend/app/text.py](backend/app/text.py) |
| Reading a listing page in the Chrome extension | One extractor per site, reading the page's data and elements | [extension/src/extractors/](extension/src/extractors/) |
| Commute time | Offline estimate from coordinates | [backend/app/geo.py](backend/app/geo.py) |
| Demo data | Three fixed listings shown when the back-end is not running | [src/api.ts](src/api.ts) |
