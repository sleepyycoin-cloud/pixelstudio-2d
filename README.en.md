# Pixelstudio 2D

Turn an idea into a finished vertical video on your own PC. Pixelstudio writes the script, records the voices, draws the images, makes characters talk, and adds music, subtitles, a thumbnail and post texts. No cloud service, no subscription, no editing skills.

**[Deutsche Anleitung](README.md)** · The interface, code comments and videos are in German.

> **Status: early.** Built and used on one Windows PC with a 16 GB NVIDIA card. The automatic setup for other PCs is new. Its logic is tested, but it hasn't yet been run from start to finish on a fresh Windows PC. Reports are very welcome.

## Why this exists

Good open models for text, speech, images and video exist, but using them together takes a lot of technical knowledge. Most tools cover one step, need a subscription, or treat German as an afterthought.

The goal is one button: pick a style, get a video you'd be happy to post. Three rules follow from it:

1. **Everything runs locally.** Your ideas, voices and videos stay on your PC.
2. **Anyone can use it.** Your AI assistant installs it, and the studio tries to fix its own errors.
3. **The story comes first.** Each style has its own writing rules, and finished scripts show what they lead to.

## Setup with an AI assistant

The package is blank. It contains no models, no keys and no personal settings.

1. Download this repository as a ZIP and unpack it.
2. Open the folder in an assistant that can run commands on your PC, such as Claude Code.
3. Write: **"Set up Pixelstudio for me."**

The assistant reads [CLAUDE.md](CLAUDE.md), checks your PC, suggests a text model that fits your graphics card, and asks before each large download.

Prefer to do it yourself? Follow [EINRICHTEN.md](EINRICHTEN.md) (German).

**You need:** Windows 11, an NVIDIA card with 16 GB of video memory recommended, and roughly 40 GB of free disk space, depending on the models you choose.

## Your first video

1. Double-click `ZENTRALE.cmd`. The studio opens in its own window.
2. Choose a style.
3. Type a topic, or leave it empty to use an included script.
4. Click **Short erstellen**. You get a script with one image per scene.
5. Change what you don't like: edit a line, ask for a new image, or drop in your own photo.
6. Click **Video erstellen**.

The result is in `Desktop\Pixelstudio Exporte`: `Final.mp4`, `Thumbnail.png`, and texts for TikTok and YouTube.

## Styles

| Style | What you get |
|---|---|
| Explainer | one everyday question, answered simply |
| Stick figure | a short thriller told to "you" |
| Fruit drama | soap opera with fruit characters |
| Reality drama | two people, one secret, one twist |

To add your own, write one entry in `Programm/stile.py` and one script in `Programm/drehbuecher.py`.

## How it works

Text, image, speech and video models don't fit on one graphics card together, so the studio loads them one after another. Long lines are split into short takes. Each talking clip is compared with its start image and redone if the character has changed. The queue survives a restart.

| File in `Programm/` | Job |
|---|---|
| `einrichten.py` | checks the PC and downloads what is missing |
| `zentrale.py` | local server, queue, workflow |
| `autor.py`, `drehbuecher.py`, `stile.py` | writing, finished scripts, styles |
| `ki.py` | text model |
| `bilder.py`, `flux.py`, `comfy_lokal.py` | images |
| `ton.py`, `sprechen.py` | voices, music, sound effects, talking clips |
| `film.py`, `follow.py` | editing, subtitles, follow button |
| `web/` | interface |

## Tests

```
pip install -r Programm/requirements.txt
python Programm/tests/test_ablauf.py
```

Every file in `Programm/tests` runs on its own, without a graphics card or models.

## How it was built

One person directs and tests the project and builds it with AI coding assistants (Claude and OpenAI Codex), which wrote most of the code.

## Use it responsibly

Check facts before you post. Label realistic AI videos where the platform asks for it. Don't imitate real people.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). The project's own code is under the [MIT License](LICENSE). Fonts and bundled nodes keep their own licenses, listed in [THIRD_PARTY.md](THIRD_PARTY.md). Models are downloaded separately under their own terms.
