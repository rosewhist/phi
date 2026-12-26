# Built-in skills

Skills in this directory are compiled into the `phi` binary and written to
`~/.phi/skills/<name>` on startup, so they are listed in the skill catalog of
every project and their scripts are real files the agent can run with `bash`
(`skills://<name>/<file>` serves the same paths).

| Skill | What it does | Entry point |
| --- | --- | --- |
| `kp-pipeline` | Course material (PPTX decks, scanned PDF textbooks) + a knowledge-point list → a Markdown knowledge-point ↔ material ↔ page mapping table and per-chapter structured descriptions (local OCR, KaTeX-checked formulas, figures/tables attached under the matching attribute, one sub-agent per chapter) | `scripts/run.py` (`doctor` / `mapping` / `chapter N`) |

## Seeding rules

`skills.SeedBuiltinSkills` runs from `project.ensureGlobalDirs` and follows two
rules that make upgrades safe:

1. **A file that already exists is never overwritten.** A user who edits a
   shipped skill keeps their edits. New files added upstream do land.
2. **A file that is missing is written again.** Deleting a shipped file (or the
   whole `~/.phi/skills/<name>` directory) restores it on the next start.

`~/.phi/skills/<name>/.builtin-version` records which version seeded the
directory; it is informational and `.`-prefixed so the skill loader ignores it.

## Adding a skill

1. Create `internal/skills/builtin/<name>/SKILL.md` with the usual YAML front
   matter (`name`, `description`). Bundled scripts go next to it (for
   `kp-pipeline` they live under `scripts/`).
2. Bump `skills.BuiltinVersion`.
3. Add a test case in `internal/skills/builtin_test.go` if the skill has a
   special layout.

Nothing else is needed: `//go:embed builtin` picks the directory up and the
startup seed copies it out.

## kp-pipeline specifics

- The pipeline needs three things from the machine: Python packages
  (`Pillow`, `PyMuPDF`, `python-pptx`, `markdown-it-py`), `node`, and the OCR CLI
  (`tools/ocr/ocr.mjs` from the OCR Buddy project, carrying the PP-OCRv5 and
  pix2text-mfr models). `python run.py doctor` reports each of them.
- `kpconfig.py` locates the OCR CLI through `KP_OCR_ROOT`, then by walking up
  for a neighbouring `OCR-buddy/`, then `~/.phi/kp-ocr`. Course decks come from
  `KP_DECKS` (default: the current directory).
- The shipped copy carries the PLC course's chapter 3 as a worked example
  (`mapping.py`, `content_ch3.py`, `attach_ch3.py`). Replace them per course:
  `mapping.py` is the only place page numbers live.

## Keeping the payload in sync

`kp-pipeline/scripts/` is a snapshot of the pipeline developed outside phi
(`project/kp-pipeline`). After changing the pipeline there, copy the files in and
bump `BuiltinVersion`:

```bash
cp project/kp-pipeline/*.py project/kp-pipeline/*.ps1 project/kp-pipeline/*.md \
   project/phi/internal/skills/builtin/kp-pipeline/scripts/
diff -rq project/kp-pipeline project/phi/internal/skills/builtin/kp-pipeline/scripts
```

The diff must stay empty (apart from `out/`, which is not shipped).
