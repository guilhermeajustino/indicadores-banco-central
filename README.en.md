# Central Bank of Brazil indicators, self-updating

[Português](README.md) · [Case page](https://guilhermeajustino.github.io/indicadores/?lang=en) · Portfolio: [guilhermeajustino.github.io](https://guilhermeajustino.github.io/?lang=en)

A daily job pulls the USD/BRL rate, the policy rate (Selic) and inflation (IPCA) from the Central Bank of Brazil public API, validates them, keeps the history and updates a chart. No server of its own and nothing beyond Python. Code and file names are in Portuguese.

```mermaid
flowchart LR
  A["SGS API"] --> B["Incremental load"]
  B --> C{"Validation"}
  C -->|pass| D["CSV + painel.json<br>committed"]
  C -->|fail| E["keep old data,<br>run turns red"]
  D --> F["Case page"]
```

## Run it

```bash
python src/coletar.py
python -m unittest discover -s tests
```

## Decisions

- **Incremental:** resumes from the last stored value, which also catches up after missed runs.
- **Revisions:** re-reads a recent window (10 days; 120 for IPCA) and replaces revised values.
- **All or nothing:** if any series is implausible or stale, no file changes.
- **Future dates:** the Selic target is published until the next meeting; only past days are kept.
- **CSV history in Git:** each commit shows what changed that day.

## Limits

- GitHub schedules can be delayed and are disabled after 60 days without repository activity.
- Validation catches implausible values, not a wrong number inside the range.
- Third-party data with no warranty: do not use it for financial decisions.
