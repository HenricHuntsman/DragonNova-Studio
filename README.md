# DragonNova Studio

A clean, modern interface for the DragonNova-LLM pure-assembly inference engine.
New code, new interface — the engine (`asm-llm`) is the headless backend.

## Install (real Linux app)
```bash
make install          # installs `dragonnova` into ~/.local/bin + app-menu entry
dragonnova --help     # run from anywhere
dragonnova "your prompt"          # one-shot (cpu backend)
dragonnova -b gpu "hello"         # SM120 GPU backend
dragonnova -b ollama -m qwen2.5-coder:7b "hi"   # any HuggingFace model
dragonnova --list-models                # list installed HuggingFace (Ollama) models
dragonnova --json "prompt"              # machine-readable output for scripts
make uninstall        # remove
```

## Run
```bash
./studio
```
Type a message and press Enter. Commands: `/help /models /backend /model /pull /threads N /tokens N /history /save FILE /version /clear /quit`.
One-shot: `./studio -p "your prompt"`. Ollama replies stream token-by-token; readline history persists in `~/.dragonnova_history`.

## Backends
- `cpu` (default): DragonNova-LLM `build/asm-llm` — native Linux ELF, pure assembly, Qwen3 `.asmbin` weights (~62 tok/s).
- `ollama`: any HuggingFace GGUF model via the local Ollama server — runs on the RTX 5060 Ti (16 GB VRAM) with 64 GB RAM spillover (~100 tok/s on a 7B).

Switch with `/backend cpu|ollama`, pick a model with `/model llama3.1:8b`, download with `/pull NAME`.
Already available: `qwen2.5-coder:7b`, `gpt-oss:20b`, `dragonbridge-gpt`, and more (`ollama list`).

Override paths with `DRAGONNOVA_ENGINE` / `DRAGONNOVA_MODEL`; pick backend with `DRAGONNOVA_BACKEND`
and Ollama model with `DRAGONNOVA_OLLAMA_MODEL`.

## Requirements
- CPU backend: the `asm-llm` engine + a Qwen3 `.asmbin` model (in `../DragonNova-LLM`).
- Ollama backend: `ollama` on PATH and the server running (`ollama serve`), model pulled (`ollama pull NAME`).
