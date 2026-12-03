# Chatbot baseline for H1

11 listings: G1, G2, G3, G4, G5, G6, E2, F1, I1, X1, X2. Uni Bern listings are left out because their legal notice asks for consent before
their content goes into online services.

## Before you start
- Use a **new, temporary chat** for every prompt (ChatGPT: "Temporary chat"; Gemini: turn off
  "Gemini Apps Activity" or use a new chat with personal context off). Otherwise the chatbot may use your real name
  or earlier chats, and the test is no longer what a new student would get.
- Use the free default model and write down its name and the date below.
- Don't edit, retry or follow up. Take the first answer as it is.

## Steps
1. **Required:** for each file in `prompts/`, paste its whole content into a new chat and copy the complete
   answer into the file with the same name in `replies/chatgpt/` (and `replies/gemini/`, or make a new folder
   for another chatbot, e.g. `replies/claude/`).
2. **Optional (stronger comparison):** do the same with `prompts_with_profile/` into `replies/<chatbot>-with-profile/`.
   These prompts add an "About me" paragraph with the same made-up student facts Flatty gets, so they show whether
   Flatty's advantage comes from knowing the facts or from its prompt.
3. Tell Claude when you're done; `score.py` picks the replies up automatically.

The profiles are made up (no real student data); the listings are public Flatfox and studentlodge listings.

## Record
| Chatbot | Model shown | Date | Who ran it |
|---|---|---|---|
| ChatGPT | | | |
| Gemini | | | |
