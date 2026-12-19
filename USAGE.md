# DragonNova Studio quick start

Run these commands from a Linux checkout. The launcher works before installation.

```bash
make check
./dragonnova --doctor
./dragonnova --list-models
```

The diagnostic command checks multiple backends. A missing optional component can produce a nonzero status. Choose a configured backend below.

## Choose a backend

| Backend | What you need | Example |
| --- | --- | --- |
| CPU | Native engine and a compatible ASMBIN file | `./dragonnova -b cpu -t 4 -n 64 "Explain recursion"` |
| GPU | Built [SM120 kernels](https://github.com/HenricHuntsman/DragonNova-LLM/blob/main/CUDA_SETUP.md), GPU chat script and weights | `./dragonnova -b gpu --temp 0.8 "Write a short story"` |
| Ollama | Running local service and an installed model | `./dragonnova -b ollama -m qwen2.5-coder:7b "Explain this loop"` |

Use a model name from `ollama list` in the Ollama example. If the service is stopped, start it with `ollama serve` in a separate terminal.

## Select native weights

Studio looks for a sibling DragonNova-LLM checkout by default. The [configuration table](README.md#backend-configuration) lists the environment overrides. Pass an explicit backend when choosing a native file.

```bash
./dragonnova -b cpu -m "$HOME/models/qwen3-0.6b-q8_0.asmbin" --json "Hello"
```

The override applies to this session. Using `-m` alone selects Ollama. For scripts, check the process exit code before consuming the JSON. Status 0 indicates a completed request. A reported backend failure returns status 1 and an `error` field. Argument errors go to standard error.

## Interactive sessions

Omit the prompt to enter the terminal interface. Use `/backend cpu`, `/backend gpu` or `/backend ollama` to switch. The Ollama backend keeps conversation context. Use `/clear` to reset it and `/quit` to exit.

## Install or remove

Run `make install` to create the user-local launcher, desktop entry and Bash completion. Keep the checkout in place because the launcher is a symbolic link. Use `make uninstall` from the same checkout to remove those entries.

## Troubleshooting

- **Missing engine** — Check `DRAGONNOVA_ENGINE` and verify the executable has run permission.
- **Missing GPU backend** — Check `DRAGONNOVA_GPU_CHAT` and the compiled kernels. A working CPU backend does not establish GPU readiness.
- **Partial output** — Check the reported backend error before retrying. Incomplete Ollama streams stay out of the model’s conversation context.

Run `python3 tests/test_studio.py` to check the interface. A skipped native inference test means the engine or model file is unavailable.
