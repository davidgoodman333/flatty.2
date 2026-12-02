# Flatty

Flatty helps students find a rental in Bern. It has a React front-end (Vite, Tailwind CSS) and a local Python back-end (FastAPI, scikit-learn, and an optional local LLM through Ollama). For how the back-end works, see [backend/README.md](backend/README.md). For every use of AI in the prototype and how far each one is, see [AI_USE_CASES.md](AI_USE_CASES.md).

## Set up on a new Mac

### One command

Open Terminal, go to the folder where you want the project, and paste:

```bash
(command -v brew >/dev/null || /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)") && \
eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)" && \
brew install git node@22 pnpm python@3.13 ollama && \
brew link --force --overwrite node@22 && \
git clone https://github.com/davidgoodman333/flatty.2.git flatty && cd flatty && \
pnpm install && \
python3.13 -m venv backend/.venv && \
backend/.venv/bin/pip install --upgrade pip && \
backend/.venv/bin/pip install -r backend/requirements.txt && \
brew services start ollama && sleep 5 && \
ollama pull qwen3:8b
```

The command asks for your Mac password once, while Homebrew installs. Expect it to take 10–20 minutes. Most of that time is the 5 GB AI model.

### What it does, step by step

1. **Homebrew**: installs the Mac package manager, unless it's already installed.
2. **Tools**: installs Git, Node.js 22, pnpm, Python 3.13 and Ollama.
3. **Code**: downloads this repository into a folder called `flatty`.
4. **Front-end packages**: `pnpm install` installs React, Vite, Tailwind CSS, Leaflet and TypeScript.
5. **Back-end packages**: creates a Python environment in `backend/.venv` and installs FastAPI, uvicorn, httpx, scikit-learn, scipy, numpy, joblib and pydantic.
6. **Local AI model**: starts Ollama and downloads `qwen3:8b`, which drafts application e-mails. This step is optional. Without it, the app writes e-mails from templates.

### Dependencies

| Part | Dependency | Defined in |
|---|---|---|
| System | Node.js 22, pnpm 10, Python 3.10+ (3.13 recommended), Ollama (optional) | [.mise.toml](.mise.toml) |
| Front-end | react, react-dom, leaflet, vite, tailwindcss, @tailwindcss/vite, @vitejs/plugin-react, typescript, oxfmt | [package.json](package.json) |
| Back-end | fastapi, uvicorn, httpx, scikit-learn, scipy, numpy, joblib, pydantic | [backend/requirements.txt](backend/requirements.txt) |
| AI model | qwen3:8b through Ollama (optional) | [backend/README.md](backend/README.md) |

## Run

**Terminal 1, back-end.** Run this from the `flatty` folder. The first two commands are only needed the first time. They collect listings (about 2.5 minutes) and train the risk model.

```bash
cd backend
.venv/bin/python -m app.scraper.run
.venv/bin/python -m app.ml.train
.venv/bin/uvicorn app.main:app --port 8000 --reload
```

**Terminal 2, front-end.** Run this from the `flatty` folder:

```bash
pnpm dev
```

Open http://localhost:8443. If the back-end isn't running, the app shows demo data.

## Chrome extension

`extension/` holds a Chrome extension (Manifest V3) that checks the listing the student is looking at. On a single listing on Flatfox, Homegate, ImmoScout24 or WG-Zimmer, a "Check with Flatty" button opens a side panel with the English title, the reply likelihood, the scam risk, the landlord's wishes and an application e-mail.

**Install it (first time).** The folder Chrome loads, `extension/dist`, is not in the repository: you build it on your own computer. You need Node.js 22 and pnpm (see "Set up on a new Mac" above; on another computer, install Node.js from https://nodejs.org, then `npm install -g pnpm`). The back-end isn't needed for the build.

1. Get the code (once) and go into the project folder:

   ```bash
   git clone https://github.com/davidgoodman333/flatty.2.git flatty
   cd flatty
   ```

   If you already have it, run `git pull` in the project folder instead.
2. Install the dependencies:

   ```bash
   pnpm install
   ```
3. Build the extension. This checks the types and creates `extension/dist`:

   ```bash
   pnpm build:extension
   ```
4. Load it in Chrome: open `chrome://extensions`, turn on **Developer mode** (top right), click **Load unpacked** and choose the `dist` folder inside the project's `extension` folder. On a Mac, press Cmd+Shift+G in the folder dialog to paste the path. A card "Flatty" appears; pin it from the puzzle-piece icon.
5. Open a listing on Flatfox, Homegate, ImmoScout24 or WG-Zimmer (reload tabs that were already open) and click **Check with Flatty**.

**Update it:** `git pull`, `pnpm install`, `pnpm build:extension`, then click the reload arrow on the Flatty card in `chrome://extensions` and reload the listing tab. `pnpm dev:extension` rebuilds on every change while you work on it.

**If it doesn't work:**

- No `dist` folder in the dialog: the build hasn't run yet, or it failed. Run steps 2 and 3 and look for an error.
- "Cannot find package 'vite'": run `pnpm install` first.
- The panel says Flatty isn't reachable: Local needs the back-end from "Run"; switch to **Online** under ⚙ instead.

**Choose the back-end:** ⚙ in the side panel switches between **Local** (`http://localhost:8000`, the back-end from "Run") and **Online** (the Vercel address, behind the developer password). Log in to the web app at the same address to use your Flatty profile; without a log-in, the panel asks a short setup that stays in this browser. To log in locally, use `http://localhost:8443`: cookies are per host name, so the API only sees it as `localhost`.

**How each site is read:**

- **Flatfox:** the extension sends the listing's link, and the back-end reads it from Flatfox's public API.
- **Homegate, ImmoScout24, WG-Zimmer:** their terms forbid automated reading, so the back-end never opens their links. After the student's click, the extension reads the one listing from the open page, shows the student what will be sent (title, rent, rooms, m², address, description), lets them correct it, and sends it as text. Homegate and ImmoScout24 show machine translations in the interface language; the extension reads the landlord's original text from the page's own data.

**Limits:**

- Nothing is read before the click, and nothing on search-result pages. The button only appears on single listings.
- Listings sent as text have no coordinates: the area is "Bern region", there is no commute estimate, and the move-in date is unknown.
- Rent comparisons use listings around Bern, and the commute is estimated from the distance, so both are rough far from Bern (the panel says so).
- If a site changes its page layout, its extractor (`extension/src/extractors/`) has to be updated. `node extension/scripts/test-extractors.mjs` checks the extractors against saved listing pages in `extension/fixtures/` (git-ignored: they contain landlords' names and copyrighted text).
