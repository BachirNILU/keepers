<p align="center"><img src="web/public/logo.svg" width="56" alt=""></p>

<h1 align="center">Keepers</h1>

<p align="center"><b>From memory card to the shots worth keeping.</b><br>
Cull a shoot in minutes, find any photo by describing it, and let your client pick their favourites.<br>
Runs on your computer. Your originals are never changed.</p>

<p align="center"><img src="docs/images/cull.webp" alt="Culling a shoot: bursts grouped, soft and blown frames flagged, the sharpest frame starred"></p>

## What it does

- **Culls for you, and tells you why.** Keepers groups bursts, stars the sharpest frame of each, and flags soft, blown-out, too-dark and duplicate shots. Every suggestion comes with a reason you can check ("sharpest of 6, 3.1× the next with highlights intact"). You make the decision.
- **Works with your editor.** Your decisions are saved as standard XMP sidecar files that Lightroom, Capture One, darktable and Bridge read. Nothing else on disk is touched.
- **Finds photos by description.** Type "red cabin 85mm 2025" or "fog over water picks". Gear, dates and words are understood. With visual search on, Keepers also finds photos by what's in them.
- **Writes captions, keywords and alt text** for the keepers you tick, with a local AI model, if you want that. You approve each one before it's saved.
- **Answers questions** about your library: "Which lens do I keep most photos with?"
- **Builds a story** of your best frames with no near-duplicates, and turns it into a private client gallery. Your client hearts their favourites; you export only those, with the GPS position removed.

## Get started

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (a one-line install), or Docker.

```bash
uv tool install "keepers[all] @ git+https://github.com/BachirNILU/keepers"
```

```bash
keepers
```

Your browser opens Keepers. Click **Import photos**, choose a folder or memory card, and start culling. To look around first, click **Try a demo shoot**.

<details>
<summary>Other ways to run it</summary>

**With Docker** (your photos are mounted read-only):

```bash
docker run -p 8765:8765 -v ~/Pictures:/photos:ro -v keepers:/data ghcr.io/bachirnilu/keepers
```

Then open the link printed in the logs (`docker logs <container>`) and import `/photos`. To export with Docker, mount a writable folder too, for example `-v ~/Exports:/data/exports`.

**From the source code:**

```bash
git clone https://github.com/BachirNILU/keepers && cd keepers
```

```bash
uv sync --all-extras && uv run keepers
```

**On JupyterHub:** add Keepers to the JupyterLab launcher once, so it starts when you click its
icon and you can close the terminal:

```bash
mkdir -p ~/.jupyter && keepers jupyter >> ~/.jupyter/jupyter_server_config.py
```

Restart your server (File → Hub Control Panel → Stop My Server → Start), then:

```bash
keepers link
```

Open your hub's address followed by the line that ends in `/keepers/api/login?token=…`. You stay
signed in for 30 days; after that, click the **Keepers** icon in the launcher. This needs
`jupyter-server-proxy` on the hub, which is there if `/user/<you>/proxy/<port>/` works.
Without it, run `keepers --no-browser --port 8790` and open the `/proxy/8790/` link it prints.

**On a remote machine over SSH:** start it the same way, forward the port
(`ssh -L 8790:localhost:8790 you@server`), and open the first link it printed.
</details>

## Culling, the fast way

<img src="docs/images/loupe.webp" alt="The large view, showing why a frame was flagged, with the rest of its burst below">

| Key | |
|---|---|
| hover ✓ / ✗ | keep / reject with the mouse (click again to undo) |
| <kbd>P</kbd> / <kbd>X</kbd> | keep / reject, and move on |
| <kbd>U</kbd> | undo the decision |
| arrows | move around |
| <kbd>Enter</kbd> | view large, with the rest of the burst below |
| <kbd>Z</kbd> or click | 100 % zoom to check focus |
| <kbd>Esc</kbd> | back to the grid |

Happy with the suggestions? **Accept suggestions** applies them all at once. Change any of them later. When you're done, **Save to files** writes the XMP sidecars.

## Find anything

<img src="docs/images/find.webp" alt="Searching for 'red cabin' finds the cabin photos">

Search understands focal lengths (`85mm`), apertures (`f/2`), ISO, years, months, lens names, and `picks` / `rejects`. The rest of what you type is matched against captions, keywords and file names, and, with visual search, against what the photos look like. Under each result Keepers says why it matched.

## Share with a client

<img src="docs/images/client.webp" alt="The client's view: a clean gallery where they tap a heart on the photos they like">

1. In **Story & share**, click **Propose a story**. Drag to reorder, remove what doesn't fit.
2. **Create client gallery**, then **Copy client link** and send it.
3. Your client hearts their favourites and presses **Send my choice**.
4. **Export** writes those photos to a folder, with GPS removed. Nothing can be exported before the client has chosen.

The link works for anyone who can reach your computer. On the same network, start Keepers with `keepers --host 0.0.0.0`. For clients elsewhere, put it behind a tunnel you trust. Behind JupyterHub, clients would have to log in to the hub, so share from your own computer instead.

## Add AI text (optional)

Everything above works without AI. To add captions, keywords, alt text and questions, run a local model with [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5vl:7b
```

```bash
ollama pull qwen3:8b
```

Then open **Settings** in Keepers, choose **Ollama**, and click **Save and test**. Any vision model and any chat model that supports tools will do. Type their names in Settings.

With Ollama, photos never leave your computer. Keepers sends the model only the pixels, re-encoded without camera data or GPS. If a description looks like the model followed text written in a photo (a URL, "five stars", "ignore…"), it's held back for you to check.

To search by what photos look like, visual search runs on your computer too. It downloads a small model on first use and is included in `keepers[all]`.

## Use it from an AI assistant

Keepers includes a read-only [MCP](https://modelcontextprotocol.io) server, so assistants like Claude Desktop can search your library and read its statistics. They can't change anything. Add this to the assistant's MCP settings:

```json
{ "mcpServers": { "keepers": { "command": "keepers", "args": ["mcp"] } } }
```

## Your data

- Your library lives in `~/.keepers`: one database plus preview images. Delete the folder to remove everything Keepers knows.
- Originals are only read. Keepers writes only XMP sidecars (when you save) and exports (when you export).
- The app answers only on your computer unless you choose `--host 0.0.0.0`. Opening it needs the private link it prints; client links only show their own gallery.
- No accounts, no analytics, nothing sent anywhere, unless you connect a model on another machine.

## Settings

Everything is optional. To set something for good, put it in `~/.keepers/.env` (see [.env.example](.env.example)): the port, model provider, model names, API key, and visual search on or off.

## For developers

How it works, the design decisions and how quality is measured are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Run `make dev` once, then `make check` before you push.

Licensed under [Apache 2.0](LICENSE).
