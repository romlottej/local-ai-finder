# Local AI Finder

![The program: a suitcase in a metal frame shows how much of the memory a model needs](docs/window.png)

You say what you want to do. It looks at your PC and names one AI model that fits, says why, downloads it and tries it out, so you see the real speed on your own machine.

There are four tasks: write down speech, chat and write, read text aloud, describe pictures. If nothing fits, it says which part is missing.

Everything runs on your own computer. There is no account, and nothing you type or load is uploaded.

## Start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/).

- **Windows:** `winget install astral-sh.uv`, then double-click `start.bat`
- **Mac**, with [Homebrew](https://brew.sh): `brew install uv`, then double-click `start.command`
- **Linux:** install uv, then run `./start.command`

The first start downloads the Python parts and takes longer. If your system has no program window for it, it opens in the browser.

Chatting and describing pictures run in [Ollama](https://ollama.com/download), a free program. Install it when the page asks for it. The other two tasks need nothing else.

## Use

1. Choose a task.
2. Press **Download and test it**. You see how fast it is on your PC and what the answer looks like.
3. Try it with your own recording, picture, question or text.
4. Too slow? The page offers the next smaller model.

## What it chooses from

| Task | Models, best first |
|---|---|
| Write down speech | Whisper large-v3, turbo, small |
| Chat and write, describe pictures | Gemma 4 in five sizes, Qwen 3.5 in two |
| Read text aloud | Kokoro |

All of them are free, also for work (MIT or Apache 2.0). The list is short on purpose. If you want to compare hundreds of chat models, [llmfit](https://github.com/AlexsJones/llmfit) does that.

## Without the window

For scripts and AI agents. Every command prints JSON:

```
uv run --no-dev --extra models python find.py
uv run --no-dev --extra models python find.py get speech
uv run --no-dev --extra models python find.py use speech talk.mp4
uv run --no-dev --extra models python find.py use voice "Dinner is ready." --speaker bf_emma
```

`--lighter 1` takes a model one step smaller.

## What it does not do well

- What fits is worked out from the memory of your PC and card. The speed is not guessed, you only know it after the test.
- The small models make mistakes. On a PC with 8 GB, the chat model writes simple notes, and it gets details wrong.
- The voice is offered in English only.
- An AMD card is used for chatting and pictures, if Ollama supports it. Speech runs on the processor then.
- Intel cards are not recognized. Everything runs on the processor.
- On a Mac with an Intel processor, only the Ollama tasks work.
- The model list is from December 2026 and does not renew itself.

Models stay on the disk when you delete this program. Whisper is in the Hugging Face cache (`.cache/huggingface` in your user folder), chat models are removed with `ollama rm NAME`.

## Tests

```
uv sync --extra window --extra models
uv run playwright install chromium
uv run pytest -n auto
```

## Licence

MIT, see [LICENSE](LICENSE). Parts by others are in [THIRD_PARTY.md](THIRD_PARTY.md).
