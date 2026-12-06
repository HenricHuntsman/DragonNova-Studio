# DragonNova — How to Use

`dragonnova` is a real installed Linux app: local AI chat with **three backends**.
Run it from the app menu, any terminal, or scripts.

## Launch
```bash
dragonnova                 # interactive Studio (recommended)
dragonnova "your prompt"   # one-shot, prints answer and exits
```
Or find **DragonNova Studio** in your Pop!_OS app menu.

## The three backends (pick with `-b` or `/backend`)
| Backend | What it runs | Speed | Use for |
|---------|-------------|-------|---------|
| `cpu` (default) | Pure-asm Qwen3-0.6B | ~60 tok/s | offline, no GPU needed |
| `gpu` | From-scratch SM120 PTX | ~7 tok/s | the Blackwell GPU path (bit-exact) |
| `ollama` | **Any HuggingFace model** | ~95 tok/s (7B) | real work, big models |

## Everyday use
```bash
# quick question (CPU)
dragonnova "The capital of France is"

# bigger/smarter model on the GPU (Ollama)
dragonnova -b ollama -m qwen2.5-coder:7b "Write a Python quicksort"

# control length / threads
dragonnova -n 200 -t 6 "Explain recursion"

# sampled (creative) output on the GPU path
dragonnova -b gpu --temp 0.8 "Once upon a time"

# machine-readable (pipe to jq / scripts)
dragonnova --json "What is 2+2?"
```

## Interactive mode
```bash
dragonnova
```
Type a message + Enter. Slash commands:
```
/backend cpu|gpu|ollama     switch engine
/model qwen2.5-coder:7b     pick an Ollama model
/pull llama3.1:8b           download a HuggingFace model
/temp 0.8   /topk 20        sampling (gpu)
/threads 6   /tokens 200    CPU threads / max tokens
/bench                      auto-pick fastest thread count
/models                     show backend + model + host specs
/history  /save FILE  /load FILE   conversation log + restore
/clear   /quit
```

## Models
```bash
dragonnova --list-models                 # what's installed
dragonnova -b ollama -m <name> "..."     # use one
# get more (any HuggingFace GGUF):
ollama pull llama3.1:8b
ollama pull mistral:7b
ollama pull gemma2:9b
```
Your RTX 5060 Ti (16 GB) runs 7B–14B fully; 64 GB RAM lets larger models spill.

## Tips
- **Best quality/speed** → `-b ollama` with a 7B–14B model.
- **Fully offline / tiny** → default `cpu`.
- **The GPU-first path** → `-b gpu` (needs the SM120 kernels built once:
  `cd ~/DragonNova-LLM/00-engine/spike-sm120 && ./run-all.sh`).
- Tab-completion works for `-b` (cpu/gpu/ollama) and `-m` (model names).

## Manage the app
```bash
cd ~/DragonNova-Studio
make install      # (re)install CLI + menu + completion
make uninstall    # remove
make check        # verify
```

## Troubleshooting
- `gpu backend not built` → run `run-all.sh` once (builds the SM120 kernels).
- `ollama: ...` → start the server: `ollama serve`.
- Slow? raise threads: `-t 6` (Ryzen 5 5600XT peaks ~2–4 threads for CPU).
## Multi-turn chat (real memory)
Interactive mode keeps conversation context (Ollama backend): the model remembers
earlier turns. `/clear` resets it. Set a persona with `--system "You are ..."`.

## Doctor & tests
```bash
dragonnova --doctor                  # check engine, model, ollama, GPU kernels
python3 tests/test_studio.py         # run the test suite (6 tests)
```
