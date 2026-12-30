# ORVEXA repository audit and redesign transfer

## Baseline (before editing)

- Original default branch: `main`, commit `70d4d44483d4d4c741f8147501d6e8e255efba35` (version 1.1.0, five commits in history).
- Native Python / PySide6 (Qt) application; six main views and two dialogs. No browser server, sensor integration or external database.
- Windows rejected the tracked filename `.gitignore.`; the remaining original source was restored into a separate checkout. History was not rewritten. All 44 baseline tests passed on Windows, Python 3.11.9 / PySide6 6.8.3, using isolated data and local/mocked HTTP.

## Findings and preservation

| Area | Original findings | Redesign / transfer |
| --- | --- | --- |
| Installation | Native launcher pins Qt; Windows checkout failed on `.gitignore.`. | Correct the invalid filename and expand ignore rules. Launcher and requirements unchanged. |
| Interface | Fixed-width cards, shared dashboard composition, similarly styled views, less differentiated navigation. | Eight distinct layouts, adaptable sidebar/rail, keyboard interaction, updated chart and typography system. |
| Measurement integrity | Original first-run cards and chart used visibly labeled sample readings; AI could use default values before manual entry. | Empty first-run panels and charts; actual saved readings only; prefilled data confirmation; no request with placeholder measurements. |
| Health logic | Metrics validation, exercise guardrails and bounded AI plans in `domain.py`; prototype, not a medical device. | Rules and thresholds unchanged, distinct sample/AI labels and local safety review. No clinical validation claimed. |
| AI | OpenAI and local-only Ollama, limited history, request handling, cancellation and credential protection. | Same adapter and protocols; clearer configuration vs actual response, multiline drafts, no live request before a saved measurement. |
| Storage | Local unencrypted SQLite, migration of old databases, no persisted API credentials, paginated measurements. | Same schema and migration; added optional OFFSET for workout session pagination. |
| Reports | JSON includes measurements, sessions and analyses; CSV measurements only; atomic output. | Separate measurement and workout tabs; same export format, scope and atomic file writer. |
| Exercise | Actual timer, partial sessions, local sample and draft AI plans. | Reorganized timeline and elapsed-progress display; original timer behavior retained. |
| Assets and documentation | Existing Earth photo, Golos Text and license; original NASA reference section. | Identical asset files; preserve NASA references and clearly state non-affiliation. |

## Verification boundaries

Baseline: 44 tests passed. Transferred redesign: 52/52 tests passed on Windows / Python 3.11.9 / Qt 6.8.3, and the actual main.py startup created an isolated database and stayed in its event loop. The redesign was previously exercised across seven logical window sizes (900x650 through 1920x1080), four simulated Qt scaling values (100%, 125%, 150%, 200%), empty/saved/working states and both dialogs on Windows. Public provider calls with real credentials, real medical data, actual sensor integration and physical display DPI settings were not tested. No new dependencies, real health database, private exports, virtual environment, secrets or local backups are part of the transfer.

The original data model and primary public interfaces remain in the project. Limitations: no clinical validation, encrypted local storage or real sensors; live AI requires user configuration and may incur provider costs. NASA references are background material, not validation of the prototype.
