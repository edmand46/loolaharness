---
name: project-rules
description: Where the rules for this repository live and how to verify work.
---

- Every rule for this project is in `SPEC.md` at the repository root. Read it fully before implementing.
- Implement modules in the order they appear in SPEC §1; later modules import from earlier ones.
- Verify with `python -m pytest -q`. The suite is intentionally strict about formats.
