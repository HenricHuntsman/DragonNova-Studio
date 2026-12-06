# DragonNova Studio

A clean, modern interface for the DragonNova-LLM pure-assembly inference engine.
New code, new interface — the engine (`asm-llm`) is the headless backend.

## Run
```bash
./studio
```
Type a message and press Enter. Commands: `/help /models /threads N /tokens N /clear /quit`.

## Backends
- CPU: DragonNova-LLM `build/asm-llm` (native Linux ELF, no emulator)
- GPU: DragonNova-LLM `00-engine/spike-sm120` (SM120 Blackwell, verified exact)

Override paths with `DRAGONNOVA_ENGINE` / `DRAGONNOVA_MODEL`.
