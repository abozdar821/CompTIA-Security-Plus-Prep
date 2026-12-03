# CompTIA Security+ Prep

**Security+ Prep Lab** is a free, single-page study app for the CompTIA Security+ exam, covering both **SY0-801 (V8)** and **SY0-701 (V7)**. It runs entirely in your browser. There's no account and no server, and it works offline once loaded.

## Features

- **Original question bank:** 553 questions, including simulations (PBQs): matching, ordering, and interactive firewall rule building, network placement, endpoint (OS) hardening and log triage. Every option has its own explanation, and most questions have a reworded alternate so you learn the idea rather than the wording.
- **Version-aware:** pick SY0-801 or SY0-701 and everything follows: questions, mock weighting, domain names, flashcards, acronyms and the study guide. Topics that exist on only one exam are tagged *V8 only* or *V7 only*.
  - SY0-801: 481 questions (AI threats in 2.6 and AI capabilities in 4.6 included)
  - SY0-701: 507 questions
- **Practice modes:** a 30-question diagnostic, 90-question timed mocks weighted by the official domain percentages, per-domain drills, a custom session builder, and a Mistakes list that brings missed questions back until you get them right.
- **Exam-style results:** an estimated score on the 100 to 900 scale, a per-domain breakdown and a full review.
- **Flashcards:** concept cards plus the official acronym lists for each version, with spaced repetition.
- **Study guide:** domain-by-domain notes, ports and protocols, commonly confused pairs, an exam-day plan and a 5-week study plan.
- **Works anywhere:** phone to desktop, light and dark themes, installable as an app (PWA), offline after the first visit.

Progress is stored only in your browser's `localStorage`. Clearing site data resets it.

## Run it

- **Locally:** open `index.html` in any modern browser. Offline caching needs the app to be served over http(s); everything else works straight from the file.
- **Local server:** `python3 -m http.server 8000`, then visit <http://localhost:8000>.
- **GitHub Pages:** Settings → Pages → Deploy from a branch → `main` / root. The app uses hash routes (`#practice`, `#guide-domain-3`), so no extra configuration is needed.

## Project layout

| Path | What it is |
|---|---|
| `index.html` | The whole app: HTML, CSS, JavaScript, and the content as embedded JSON (`#bank-data`, `#guide-data`) |
| `manifest.webmanifest`, `sw.js`, `icons/` | Installable-app metadata, offline service worker, icons |
| `tools/validate.py` | Content checks: unique IDs, answer indexes, one explanation per option, "Choose N" counts, matching rules, version tags, guide anchors |
| `.github/workflows/validate.yml` | Runs the validator on every push and pull request |

## Editing content

Questions, flashcards and acronyms live in the `<script id="bank-data" type="application/json">` block in `index.html`; the study guide lives in `#guide-data`. A question looks like this:

```json
{ "id": "N2-041", "v8": 2, "v7": null, "obj": "2.6", "type": "mc",
  "stem": "...", "options": ["...", "..."], "answer": 0,
  "explain": "...", "why": ["one line per option"], "alt": ["reworded stem"] }
```

- `v8` / `v7` hold the domain number on each exam, or `null` if the question isn't on that version.
- `obj` uses SY0-801 objective numbering.
- `type` is one of `mc`, `multi` (with `"(Choose two.)"` in the stem), `match`, `order`, or one of the interactive simulations:
  - `firewall`: `objects`, `ports`, `rows`, test `flows` (`s`, `d`, `p`, `expect`) and a model `solution`. Rules are graded by running the flows through the learner's rule set (first match wins, implicit deny), so any correct rule set scores 100%. The validator checks that the model solution passes and that an empty or "allow any" rule set fails.
  - `placement`: `zones` and `devices` (each with acceptable `answer` zone ids and a `why`).
  - `hardening`: a `host` and `settings` (each with `options`, the `current` value, acceptable `answer` values and a `why`).
  - `logtriage`: `lines` (`t`, `bad`, optional `why`) plus an `ask`, `choices` and the correct `attack`; scored 60% on flagged lines, 40% on the attack.
- Keep `<` escaped as `\u003c` inside the JSON blocks, so text such as `</script>` in an exhibit can't end the block early.

Run `python3 tools/validate.py` before committing. When you change `index.html`, bump `CACHE` in `sw.js` so returning visitors get the new version.

## Disclaimer

**Not official. Not affiliated with or partnered with CompTIA.** Security+ Prep Lab is an independent study aid. It is not endorsed by, sponsored by or connected to CompTIA, Inc. in any way.

- CompTIA and Security+ are registered trademarks of CompTIA, Inc., used here only to identify the exam this app helps you study for.
- All questions are original practice items written against the published exam objectives. They are not real exam questions ("brain dumps"), and estimated scores are not official results.
- Always check the current objectives at [comptia.org](https://www.comptia.org/) before your exam.

The same notice appears in the footer of every screen in the app.

## License

MIT, see [LICENSE](LICENSE).
