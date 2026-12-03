# Is Flatty allowed to scrape these sites?

Checked on 30 October 2026. This is the team's own assessment for the SAI2 prototype, not legal advice.

## Short answer

| Source | robots.txt | Terms of use | Flatty's decision |
|---|---|---|---|
| **Flatfox** | Allows `/` for every bot. Only `/admin/`, `/partner/` and similar are blocked. | [AGB §4.2](https://flatfox.ch/c/de/agb/): reuse of published listings is reserved to the advertiser and Flatfox. No explicit ban on automated access. | **Enabled for the prototype**, through the public JSON API at a low request rate. Flatty stores facts only, links back and doesn't republish. |
| **Homegate** (SMG) | Partly allowed. Many query parameters are blocked. | [SMG AGB §7](https://www.homegate.ch/c/de/ueber-uns/rechtliches/agb): "Verboten ist es insbesondere, die auf den Marktplätzen zugänglichen Inhalte systematisch auszulesen (z.B. durch Scraping)". §15b lets SMG act against "unzulässiges Crawling". | **Disabled.** Pasted links aren't opened either. Users paste the listing text instead. |
| **ImmoScout24** (SMG) | Partly allowed. | Same SMG terms as Homegate. | **Disabled.** Same as Homegate. |
| **WG-Zimmer** | Listings aren't blocked. | [AGB §8](https://www.wgzimmer.ch/wgzimmer/agb.html): "Dritte dürfen Inserate oder Teile von wgzimmer.ch ohne unsere Zustimmung nicht übernehmen, auch nicht automatisiert." | **Disabled.** |
| **Uni Bern Welcome Center housing board** | Allows the accommodation pages. | [Legal notice](https://www.unibe.ch/legal_notice/index_eng.html): copying is allowed "for personal, academic and non-commercial use". Commercial use, and storing the content on other servers or feeding it into online services, needs prior written consent. | **Enabled for the local, academic, non-commercial prototype.** Hosts' names, e-mails, phone numbers and street addresses are cut off before saving. |
| **studentlodge.ch** (non-profit, formerly VBSL) | Allows all bots except a list of SEO crawlers. | [AGB](https://www.studentlodge.ch/AGB-315) only cover tenancy. No restriction on using the website. | **Enabled.** One request per run. |
| **HousingAnywhere** | Mostly allowed. | [Terms §5.9](https://housinganywhere.com/terms) forbid "web spiders, crawlers, or similar tools". §8.7.2 forbids automated collection. | **Disabled.** |
| **newhome** | Listings not blocked. | Couldn't be read: the site answers bots with HTTP 403. | **Disabled.** Flatty never works around bot blocking. |
| **students.ch** | Listings not blocked. | Pages sit behind an automatic bot check. | **Disabled**, for the same reason. |
| comparis, anibis, tutti | anibis and tutti block many bots. | Not yet reviewed. anibis and tutti belong to SMG, like Homegate. | **Not collected.** A user-pasted link to such a site is fetched once, only if robots.txt allows it, and isn't stored. |

### Photos

Flatty shows photos from Flatfox and studentlodge by **linking to the image files on the original site**. The student's browser loads them from flatfox.ch or studentlodge.ch. Flatty never downloads, stores or re-hosts them, each photo is credited, and the original listing is linked. Photos are copyrighted, usually by the advertiser, and Flatfox holds a licence (AGB §4.1). Linking is acceptable for this non-public prototype. The Uni Bern board only has photos in PDFs, which Flatty doesn't open.

robots.txt alone doesn't decide the question. Homegate and WG-Zimmer allow bots in robots.txt but forbid scraping in their terms. Flatty follows the stricter of the two.

## Swiss legal background

1. **Unfair competition (UWG Art. 5 lit. c).** It is unfair to take over someone else's market-ready work product "by technical reproduction processes, without reasonable own effort". The Federal Supreme Court applied this to scraped property listings in [4C.336/2004](https://servat.unibe.ch/dfr/bger/2005/050204_4C-336-2004.html) (BGE 131 III 384, 2005). It found no violation because the scraper had invested substantial effort of its own. Flatty processes the data (risk model, fit model, matching) and doesn't copy listings 1:1. That supports Flatty's position, but it is no licence to mirror a competitor's database.
2. **Copyright (URG).** Listing texts and photos can be protected works. Flatty therefore doesn't show or re-host descriptions or images. It shows facts (rent, rooms, m², area) and links to the original listing. Switzerland has no separate database right like the EU's.
3. **Contract (terms of use).** Terms bind users who accepted them, for example when registering. A purely browsing bot is a grey area in Swiss law. The team doesn't rely on that grey area: where terms forbid scraping, Flatty doesn't scrape.
4. **Criminal law (StGB Art. 143bis, unauthorised access to a data system).** This only applies if protection is circumvented. Flatty never logs in, never bypasses captchas or bot protection (Flatfox uses DataDome) and stops on HTTP 401/403.
5. **Data protection (revDSG, in force since 1 September 2023).** Listings can contain personal data (landlord names, phone numbers, addresses). Flatty follows proportionality and purpose limitation:
   - It doesn't store contact persons, phone numbers, e-mails or images. Agency company names and the public address are kept.
   - Listings that haven't been seen for 14 days are deleted automatically (`FLATTY_RETENTION_DAYS`).
   - Without an account, the student's profile isn't stored. It is sent with each request and forgotten.
   - With an account (added 15 November 2026), the back-end stores the student's e-mail address, a password hash, the profile and the saved homes, so that Flatty can remember them. This is the student's own choice, and "Delete account" erases all of it. A saved home is erased with its listing after 14 days offline. A saved pasted listing keeps its facts (title, rent, size, link, no description and no contact details) until the student removes it.

## Private test

The online test runs Flatty from a team member's own computer, and testers reach it through a tunnel ([README.md](README.md), "Online test through Vercel"). The listings, the accounts and the models stay on that computer, behind the developer password. Two points follow:

- **Uni Bern housing board.** Its legal notice asks for written consent before content is stored on other servers or fed into online services. On a team member's own computer the data doesn't move to another server, although testers reach it online. On a rented server it would move, so there the source would have to be switched off in `app/scraper/sources.py`.
- **Accounts hold personal data.** Testers should know what is stored (see above) before they sign up.

## What the code enforces

- `app/scraper/sources.py` is the single place where each source is enabled or disabled, with the reason.
- `app/scraper/compliance.py` and `app/scraper/robots.py`:
  - check robots.txt before every request (RFC 9309, including `*` and `$` wildcards);
  - send an honest user agent (`FlattyBot/0.1`) with a contact (set `FLATTY_CONTACT`);
  - wait at least 2 seconds between requests, with a hard cap of 40 requests per run;
  - honour `Retry-After` on 429 and stop on 401/403.
- Request budgets per run: Flatfox 60, Uni Bern 90, studentlodge 5.
- Automatic refresh: at most once every 24 hours per source (a failed run is retried after 3 hours at the earliest). When a student opens a listing, Flatty checks it at the source with **one request, at most once an hour per listing**. All of this shares one rate limit per site (one request every 2 s) and a robots.txt cache renewed daily.
- Listings that a source has taken offline are hidden right away and deleted after 14 days. Flatty doesn't keep data about rented-out flats.
- A full run currently needs about 65 requests in total (Flatfox about 16 for about 730 listings, Uni Bern 48 for 42 listings, studentlodge 1 for 24 offers). It takes about 2.5 minutes.

## Chrome extension

Added on 2 December 2026 with the Chrome extension in `extension/` (see the main [README](../README.md)). It lets a student check the listing they are looking at on Flatfox, Homegate, ImmoScout24 or WG-Zimmer. These rules are built into the extension.

For Homegate, ImmoScout24 and WG-Zimmer the extension is **automated pasting**: it does what the student could do by copying the listing text into Flatty's "paste the text" box, and nothing more.

| Rule | How the extension keeps it |
|---|---|
| One listing, only after the student clicks | The button appears only on a single listing page (checked by its address). The page is read only when the student clicks "Check with Flatty", one listing per click. Search results are never read, nothing is read in the background, prefetched or crawled. |
| Homegate, ImmoScout24 and WG-Zimmer go as text, never as a link | The text is read from the page in the student's own browser. Their addresses are never sent to `/api/check-link`: the service worker refuses any link that isn't Flatfox (and the back-end answers 451 for them anyway). |
| Flatfox goes as a link | The back-end reads it from Flatfox's public listing API, as allowed in `app/scraper/sources.py`. |
| No getting around protections | The extension reads only what the page already shows the student. It never solves bot checks or captchas and never logs in to these sites. |
| The student sees and controls what is sent | Before anything is sent, the side panel shows the title, rent, rooms, m², address and description, and the student can correct or cut them. Only that text goes to Flatty. |
| Nothing is kept | The back-end doesn't store pasted listings. The extension keeps the read listing only in memory (`chrome.storage.session`, gone when Chrome quits). The profile and settings stay in this browser (`chrome.storage.local`, never synced to Google). |
| Only Flatty | The extension talks only to the Flatty back-end chosen in its settings: no analytics, no error reporting, no other servers. |

Homegate and ImmoScout24 show listings machine-translated into the interface language. The extension reads the landlord's original title and description from the data the page itself contains (the listing in the address, nothing else), so that Flatty judges the listing's real language. This is still the one listing the student opened.

Two findings from building it:

- Whether WG-Zimmer's "auch nicht automatisiert" (AGB §8) or SMG's "systematisch auslesen" (§7) covers a tool the student uses on one listing is not settled. The extension is therefore limited to the student's own use: one listing, after a click, not stored.
- On 30 November 2026, Flatfox's detail endpoint (`/api/v1/public-listing/<number>/`) returned altered facts to Flatty's back-end (rent about 1.4 times higher, one room more, other addresses), while a browser got the real ones. Flatty now reads Flatfox's list endpoint (`/api/v1/public-listing/?pk=<number>`, in `fetch_one` in `app/scraper/flatfox.py`), which gives the real facts. Altering data for bots is a measure against automated use, so "no explicit ban on automated access" (table above) doesn't mean automated use is welcome.
