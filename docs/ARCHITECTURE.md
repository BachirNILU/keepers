# How Keepers works

Keepers is one Python process with a React interface built into it. It reads your photos, keeps
what it learns in one SQLite file, and writes only where you tell it to. Everything that decides
what is a good frame is ordinary, testable code. AI models are used for language only: captions,
keywords, alt text and questions.

```mermaid
flowchart LR
    subgraph You
      B[Browser<br/>React + TanStack]
      C[Client's browser<br/>private gallery link]
      A[AI assistant<br/>MCP, read-only]
    end
    subgraph Keepers["keepers (one process)"]
      API[FastAPI<br/>owner cookie / client token]
      ING[Import<br/>EXIF, previews, quality]
      Q[Culling<br/>focus, exposure, bursts]
      S[Search<br/>filters, BM25, CLIP, RRF]
      D[Describe<br/>vision model, guard]
      K[Ask<br/>tool-calling loop]
      SH[Story & share<br/>MMR, galleries, export]
      M[MCP server]
      DB[(SQLite<br/>~/.keepers)]
    end
    F[(Your photo folders)]
    X[XMP sidecars, exports]
    L[Model server<br/>Ollama or OpenAI-compatible]

    B --> API
    C --> API
    A --> M
    API --> ING & S & D & K & SH
    ING --> Q
    ING -- read only --> F
    ING & Q & S & D & K & SH & M --> DB
    D & K --> L
    API -- after your approval --> X
```

## The pieces

| Module | Job |
|---|---|
| `ingest.py` | Finds images (JPEG, PNG, TIFF, WebP, and ten RAW formats via their embedded preview), reads EXIF, writes previews, measures quality in parallel, skips unchanged files on re-import. |
| `quality.py` | Measures focus and exposure, groups bursts, picks the keeper of each burst. |
| `search.py`, `embed.py` | Understands the query, filters, ranks by words and by looks, fuses the rankings. |
| `vision.py` | Asks a vision model for a caption, alt text and keywords; validates and guards the answer. |
| `ask.py` | A small tool-calling assistant that answers questions from the library. |
| `share.py` | Story builder, client galleries, export without GPS. |
| `xmp.py` | Reads and merges XMP sidecars without losing fields other apps wrote. |
| `agreement.py` | How often the suggestions agree with your own decisions. |
| `mcp_server.py` | Read-only tools for AI assistants. |
| `api.py`, `cli.py` | The HTTP API, the login link, background jobs, the command line. |
| `web/` | The interface: React 19, TypeScript, Tailwind, TanStack Query and Virtual. |

## Culling

Every photo is measured on a 1024 px version:

- **Focus**: variance of the Laplacian, computed on a 4 × 4 grid of tiles; the sharpest tile
  counts, so a sharp subject on a soft background still scores as sharp.
- **Highlights clipped**: share of pixels at 250 or above. **Shadows crushed**: share at 5 or below.
- **Perceptual hash** (pHash) for "looks the same".

A frame is suggested for rejection when focus is under 60, more than 4 % of highlights are
clipped, or more than 45 % of shadows are crushed. Frames taken within 2 seconds of each other
whose hashes differ by at most 22 bits form a burst; the keeper is the sharpest frame with intact
exposure, and the reason names the margin ("sharpest of 6, 3.1x the next"). Other frames of the
burst become "maybe". A single frame that is near-identical to an earlier one (hash distance 6 or
less) is marked as a duplicate and drops from keeper to maybe. All thresholds are settings.

Why not a model? A photographer needs to know *why* a frame was flagged, the result must be the
same every time, and it must run on a laptop at hundreds of photos a minute. These rules do all
three, and the agreement screen shows how well they match your own taste. See
[ADR 0001](adr/0001-deterministic-culling.md).

## Search

1. **Understand** the query: focal length (`85mm`), aperture (`f/2`), ISO, year, month, lens
   names taken from your own library, `picks` and `rejects`. What remains is free text.
2. **Filter first**: the filters become SQL, so ranking only ever sees photos that qualify.
3. **Rank twice**: BM25 over captions, keywords, file and folder names and gear; and, when visual
   search is on, CLIP ViT-B/32 similarity between the text and each photo's image embedding.
4. **Fuse** with Reciprocal Rank Fusion (k = 60), which needs no score calibration between the two.
5. **Explain**: each result says why it matched.

For the visual ranking, a photo is kept when the query fits it better than the neutral caption
"a photo" does (margin of at least 0.01) and it scores within 0.04 of the best match. Raw scores
alone don't separate well: on ten real sample photos (not in the repository) true matches scored
0.23-0.29 and misses up to 0.22, while the margin was +0.014 to +0.062 for matches and at most
+0.009 for misses, on both real and generated images.
See [ADR 0004](adr/0004-hybrid-search.md).

## AI text

**Describe.** Only photos you kept are described. The model receives the pixels alone, re-encoded
at 1024 px without EXIF, GPS or file names, and must answer in a JSON schema. Invalid output is
sent back with the error, up to three attempts. The prompt has a version hash stored with every
description, so you know which prompt wrote what. A guard holds back answers that look like the
model obeyed text inside the photo (URLs, e-mail addresses, "ignore", "five stars", odd
keywords). Nothing is saved to files until you approve it.

**Ask.** A loop of at most five model calls with two tools: `library_stats` (a fixed, parameterised
SQL query; the grouping column is chosen from a whitelist) and `search_photos` (the search above).
Arguments are validated with Pydantic. The tools can only read. The answer lists which tools ran.
There is no agent framework: the loop is short enough to read in one screen. See
[ADR 0002](adr/0002-no-agent-framework.md).

**Models** are reached through the OpenAI-compatible chat API, so the same code talks to Ollama,
vLLM, LM Studio or a cloud endpoint. Ollama is the default suggestion because photos then never
leave the machine. Calls, tokens and seconds per task are recorded and shown under Quality. See
[ADR 0003](adr/0003-local-first-models.md).

**MCP.** `keepers mcp` serves three read-only tools (`search_photos`, `get_photo`,
`library_stats`) over stdio, marked read-only so assistants can tell. File paths are not exposed.

## People approve every write

| Change | Who approves |
|---|---|
| Ratings and rejects written to XMP | you, with **Save to files** |
| Captions, keywords and alt text | you, one by one or **Approve** for those not held back |
| Which photos are exported for a client | the client, with **Send my choice**; export is refused before that |

See [ADR 0005](adr/0005-people-approve-writes.md).

## Security and privacy

- The server listens on 127.0.0.1 unless you choose otherwise. The owner opens it with a link
  holding a random token (stored with mode 0600); the token becomes an HttpOnly, SameSite=strict
  cookie and is compared in constant time.
- A client link carries its own random token and reaches only that gallery's previews and picks.
- Exports drop the GPS position; previews sent to models and clients carry no metadata.
- Static files are served only from inside the app's folder.
- `tests/test_redteam.py` tries SQL injection, tool misuse, guessed and reused tokens, path
  traversal and gallery names that try to escape the export folder.
- CI scans for secrets (detect-secrets), runs CodeQL, and Dependabot keeps dependencies current.

## Measuring quality

| What | Where | Data |
|---|---|---|
| Culling vs known labels (kappa, recall) | `evals/run.py` | generated demo shoot |
| Injection guard: attacks caught, false alarms | `evals/run.py` | fixed attack and clean captions |
| Visual search precision, unrelated queries return nothing | `evals/run.py --visual` | generated demo shoot |
| Agreement with you (kappa, precision, recall) | Quality screen | your own decisions; bulk-accepted ones are excluded |
| Model calls, tokens, seconds per photo | Quality screen | your own usage |

CI fails when an evaluation drops below its threshold. The generated shoot checks that the logic
works; it says nothing about taste. Only the agreement screen, on your own photos, does.

## Delivery

- `pip install` gives a ready app: a build hook compiles the interface into the wheel, using
  Node.js from PyPI when none is installed.
- CI: lint, types, secret scan, tests, evaluations, web type-check, unit tests and build, the
  wheel (installed and run), and the Docker image.
- A tag `v*` publishes a GitHub Release with the wheel and a multi-arch image on ghcr.io with
  provenance and an SBOM.

## Known limits

- The injection guard is a pattern list. It catches the common cases and every hit is checked by
  you, but a determined phrasing can slip through, which is why descriptions are never saved
  without your approval.
- RAW files are judged on their embedded JPEG preview.
- One owner per library; no user accounts.
- Client links need your computer to be reachable by the client.

## Taking it to the cloud (not built)

For a studio with many photographers the same design maps onto managed services: Blob Storage for
originals and previews, Container Apps for the API with a managed identity, Azure AI Search for
the hybrid index, models through Microsoft Foundry, Entra ID for photographers and signed,
expiring links for clients. The decisions above (rules for culling, filters before ranking, people
approving writes) stay the same.
