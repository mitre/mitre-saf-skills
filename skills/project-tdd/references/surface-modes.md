# Verification Surfaces — matching Gate 18's live proof to what the card touched

Every card resolves a **surface**: the kind of artifact its Files section touches.
The surface selects (a) the Gate 18 live-proof method and (b) which surface-scoped
gates apply. Resolution is deterministic — read the card's Files section and the
diff, do not guess from the epic's general shape. A card touching two surfaces
(e.g. an API change plus its CLI caller) resolves BOTH and owes each its proof.

This file is the accretion point for surface knowledge: when a new surface or a
new live-proof method earns its place (an incident, a repeated card shape), add a
row HERE — SKILL.md stays stable. Same pattern as `document-mode.md`.

## Resolution

| Surface | Resolved from (file/artifact signals) |
|---|---|
| `ui` | component/template/style files (`.vue`, `.tsx`, `.haml`, `.svelte`, render-affecting JS/TS, stylesheets) |
| `api` | route/controller/handler/serializer definitions, request/response schemas, OpenAPI specs |
| `cli` | binary entry points and argument handling (`main.go`, `cmd/`, `bin/`, CLI flag parsing, shell entry scripts) |
| `package` | packaging manifests and lifecycle (`*.spec`, `Dockerfile*`, `package.json` publish config, install/uninstall scripts, Makefile install targets) |
| `docs` | prose deliverables — delegates entirely to `document-mode.md` |
| `data` | migrations, seeders, schema changes, ETL/import-export code |
| `library` | shared code consumed by other surfaces (no runnable interface of its own) |

If nothing matches, the surface is `library` by default — its proof is exercising
the changed code through a real consumer or fixture, never a tautological unit
test of the helper alone.

## Live proof per surface (Gate 18 method column)

| Surface | Live proof before close |
|---|---|
| `ui` | Navigate the real page, exercise the feature end-to-end, visual evidence (screenshot/snapshot). Gates 9, 12, 13 apply verbatim |
| `api` | Request against the RUNNING service — `curl`/HTTP client with real auth — response shape AND values pasted. Gate 19 applies when the response shape changed |
| `cli` | Build the real artifact, run the actual command against real input/config; paste stdout, stderr, and exit code. `go vet`/compiler check is Gate 10 |
| `package` | Build the artifact and exercise its lifecycle in the target environment (install → upgrade → remove, or the equivalent); paste the command output proving each stage |
| `docs` | → `document-mode.md`: primary-source re-verification of every changed claim |
| `data` | Before/after state — row counts, sample records, or fixture diff showing the migration did exactly what the card claimed |
| `library` | Exercise through a real consumer path (the surface that calls it) or a purpose-built fixture script checked into the repo; a unit test of the helper in isolation is necessary but not sufficient |

## Gate applicability

- **`ui`-scoped gates** (apply only when surface is `ui`): Gate 9 (Playwright live
  validation), Gate 12 (design system compliance), Gate 13 (visual verification).
  On any other surface these are n/a — STATE that in card notes, do not silently
  skip.
- **`api`-scoped**: Gate 19 (7-layer atomic) applies to response-shape changes.
- **All other gates are universal** — they apply on every surface unchanged.

## The rule that makes this work

Gate 18's obligation — *the changed artifact must be exercised through its real
interface before close* — never changes. Only the method does. "Tests pass" is
never the proof on any surface; the proof is the artifact behaving correctly
through the interface a user (human or program) actually touches.
