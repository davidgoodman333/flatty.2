# Flatty Chrome extension

The folder Chrome loads, `extension/dist`, is not in the repository: build it once on your own computer. You need Node.js 22 and pnpm. From the project folder (one level up):

```bash
pnpm install
pnpm build:extension
```

Then in Chrome: `chrome://extensions` → turn on **Developer mode** → **Load unpacked** → choose `extension/dist`.

To update: `git pull`, `pnpm install`, `pnpm build:extension`, then click the reload arrow on the Flatty card.

More (choosing Local or Online, how each site is read, limits, troubleshooting): the section "Chrome extension" in the project's [README](../README.md).
