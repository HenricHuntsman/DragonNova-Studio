# DragonNova Studio

**Local AI. Native inference. Independent development.**

DragonNova Studio is an experimental Linux application for interacting with local language models through interchangeable inference backends. It provides a terminal-based workspace for DragonNova-LLM's native assembly CPU engine, experimental NVIDIA Blackwell GPU research, and Ollama.

The project is part of the DragonNova and DragonHub engineering initiative: exploring efficient, inspectable computing systems without requiring a hosted AI service.

![Status](https://img.shields.io/badge/status-experimental-orange)
![Platform](https://img.shields.io/badge/platform-Linux-blue)
![Interface](https://img.shields.io/badge/interface-Python%203-3776AB)
![Version](https://img.shields.io/badge/development-v2.1-008080)

> **Development preview:** This repository is under active development. Interfaces, backend contracts and performance may change. No stable release is currently claimed.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Backend configuration](#backend-configuration)
- [Performance](#performance)
- [Testing and diagnostics](#testing-and-diagnostics)
- [Repository structure](#repository-structure)
- [Privacy and limitations](#privacy-and-limitations)
- [Development roadmap](#development-roadmap)
- [Contributing and licensing](#contributing-and-licensing)

## Features

- Interactive terminal chat and one-shot prompts.
- Native x86-64 assembly CPU inference through DragonNova-LLM.
- Experimental SM120 GPU backend for Blackwell research.
- Local Ollama integration with streamed responses and multi-turn context.
- Configurable system prompts for Ollama conversations.
- Model selection, thread tuning and CPU benchmarking.
- Conversation export and basic context restoration.
- JSON output for scripts and integration with other tools.
- Host hardware detection and backend diagnostics.
- User-level installation, Linux application-menu launcher and Bash completion.

The current interface is a terminal application, not a standalone graphical IDE. The Python front-end is separate from the native inference engines.

## Architecture

```mermaid
flowchart TD
    U[Terminal / application launcher / scripts] --> S[DragonNova Studio]
    S --> C[CPU backend]
    S --> G[Experimental GPU backend]
    S --> O[Local Ollama API]
    C --> A[asm-llm executable]
    A --> W[Qwen3 asmbin weights]
    G --> P[gpu_chat.py / SM120 kernel pack]
    O --> M[Installed Ollama models]
    S --> D[Host detection and diagnostics]
```

| Backend | Execution path | Status |
| --- | --- | --- |
| CPU | Native assembly executable and Qwen3 .asmbin weights | Development baseline |
| GPU | Python launcher for experimental SM120 PTX kernels | Experimental; separate build required |
| Ollama | Local HTTP API at 127.0.0.1:11434 | Streaming and multi-turn chat implemented |

Studio does not contain model weights or the complete inference engine. DragonNova-LLM and Ollama are separate dependencies.

## Requirements

- Linux with Python 3, including its readline module.
- Git and Make for installation from source.
- CPU mode: compatible x86-64 DragonNova-LLM executable and matching model weights. The current reference configuration uses AVX2 and FMA.
- GPU mode: compatible Blackwell hardware, drivers and a built SM120 kernel pack.
- Ollama mode: Ollama installed, local service running, and a compatible model downloaded.
- Sufficient system memory and VRAM for the selected model.

The reference development machine is documented in [PROFILE.md](PROFILE.md). Other Linux configurations have not been comprehensively validated.

## Installation

Clone into a persistent workspace, preferably next to your existing DragonNova-LLM checkout.

```bash
git clone https://github.com/HenricHuntsman/DragonNova-Studio.git
cd DragonNova-Studio
make check
make install
export PATH="$HOME/.local/bin:$PATH"
dragonnova --version
dragonnova --doctor
```

Installation creates a symlink in ~/.local/bin, an application-menu entry and Bash completion files. It does not require sudo with the default prefix. Keep the checkout in place because the launcher refers to it.

Alternatively, run without installing:

```bash
./studio
```

To remove the installed launcher and associated menu/completion entries:

```bash
make uninstall
```

This does not remove the source checkout, model weights or saved conversations.

## Usage

### Native CPU inference

```bash
dragonnova -b cpu "Explain how a Linux ELF executable works."
dragonnova -b cpu -t 4 -n 128 "Explain ARM64 registers."
```

### Ollama

Start the local Ollama service if it is not already running, then download a compatible model if needed.

```bash
ollama pull qwen2.5-coder:7b
dragonnova --list-models
dragonnova -b ollama -m qwen2.5-coder:7b
```

Use a custom system prompt:

```bash
dragonnova -b ollama -m qwen2.5-coder:7b \
  --system "You are a Linux development assistant."
```

### Experimental SM120 GPU

```bash
dragonnova -b gpu --temp 0.7 --topk 20 "Hello"
```

This requires the separately prepared SM120 backend. Review the engine's build scripts and hardware requirements before running them.

### Script integration

```bash
dragonnova -b cpu --json -n 32 "Hello"
```

Successful one-shot JSON responses include `backend`, `text` and `stats`. A reported generation failure returns exit status 1 and a JSON `error` field. See the [usage guide](USAGE.md) for examples.

### Interactive commands

| Command | Purpose |
| --- | --- |
| /help | Display commands |
| /backend cpu\|gpu\|ollama | Select inference backend |
| /models | Show active model and host details |
| /model NAME | Select an Ollama model and reset context |
| /pull NAME | Download a model through Ollama |
| /threads N | Set CPU threads |
| /tokens N | Set generation limit |
| /temp F, /topk N | Configure experimental GPU sampling |
| /bench | Benchmark CPU thread counts |
| /history | Inspect conversation log |
| /save FILE | Export conversation as text |
| /load FILE | Restore basic Ollama message context |
| /clear | Clear Ollama context and screen |
| /version | Show version |
| /quit | Exit |

See [USAGE.md](USAGE.md) for additional examples.

## Backend configuration

| Environment variable | Purpose |
| --- | --- |
| DRAGONNOVA_ENGINE | Override native CPU executable path |
| DRAGONNOVA_MODEL | Override the native CPU and GPU model path |
| DRAGONNOVA_GPU_CHAT | Override experimental GPU launcher path |
| DRAGONNOVA_BACKEND | Default backend |
| DRAGONNOVA_OLLAMA_MODEL | Default Ollama model |
| DRAGONNOVA_THREADS | CPU thread count |
| DRAGONNOVA_TEMP | GPU sampling temperature |
| DRAGONNOVA_TOPK | GPU top-k sampling |
| DRAGONNOVA_SYSTEM | Ollama system prompt |

Example:

```bash
export DRAGONNOVA_ENGINE="$HOME/DragonNova-LLM/build/asm-llm"
export DRAGONNOVA_MODEL="$HOME/DragonNova-LLM/models/qwen3-0.6b-q8_0.asmbin"
dragonnova --doctor
```

Use `-b cpu -m /path/to/model.asmbin` or `-b gpu -m /path/to/model.asmbin` for a one-run override. Without an explicit backend, `-m` selects an Ollama model.

## Performance

Reference development hardware: AMD Ryzen 5 5600XT (6 cores / 12 threads), 62 GiB usable RAM, NVIDIA RTX 5060 Ti with 16 GB VRAM, Pop!_OS 26.04 LTS.

| Backend | Recorded development figure |
| --- | ---: |
| Native CPU, Qwen3-0.6B | Approximately 60–65 tokens/s |
| Experimental SM120 PTX | Approximately 7 tokens/s |
| Ollama, 7B model | Approximately 95 tokens/s |

These figures are reported in the existing project documentation, not independently reproduced benchmarks. They use different engines and model configurations and are not directly comparable. Performance depends on quantization, context length, thread count, drivers and hardware. Reproducible benchmark logs are a development priority.

## Testing and diagnostics

```bash
make check
dragonnova --doctor
python3 tests/test_studio.py
# Optional, with pytest installed:
python3 -m pytest tests/ -q
```

The [Studio workflow](.github/workflows/studio.yml) runs the CLI tests and checks installation in a temporary directory. Thirteen tests run without weights. One additional test runs real CPU inference when `DRAGONNOVA_ENGINE` and `DRAGONNOVA_MODEL` point to the engine and weights, or the default files exist. A skipped inference test leaves model execution unverified.

The doctor checks component presence and local Ollama availability; it is not a complete inference validation. Missing optional backends can produce a nonzero diagnostic exit status.

## Repository structure

```text
DragonNova-Studio/
├── studio.py                 # Main terminal interface and backend dispatch
├── studio                    # Direct launcher
├── dragonnova                # Installable command launcher
├── dragonnova.desktop        # Terminal-based desktop menu entry
├── dragonnova.profile.json   # Reference system profile
├── lib/                      # Host detection and supporting code
├── completion/               # Bash completion
├── tests/test_studio.py       # Development tests
├── Makefile                  # Install, uninstall and checks
├── PROFILE.md                # Reference hardware
├── USAGE.md                  # User documentation
└── README.md                 # Project overview
```

## Privacy and limitations

Local execution is a core design objective. The inspected Studio implementation sends Ollama chat requests to localhost; no hosted AI API is required. Model downloads and repository updates may require network access. External engines and their dependencies have separate privacy and security properties.

Interactive input history is stored in ~/.dragonnova_history. Conversation exports are plain text, not encrypted. Avoid placing credentials or sensitive information in prompts or public issue reports.

Current limitations include:

- CPU and experimental GPU prompts are single-turn; full message context is implemented for Ollama.
- Text-based conversation restoration does not reliably preserve multiline messages.
- Inference depends on separate model files and compatible backend executables.
- Model listing requires the Ollama executable.
- No native graphical editor, ELF explorer, ARM64 execution integration or agent tool-execution system is implemented in this repository yet.
- A full security review, cross-distribution test matrix and packaging validation remain outstanding.

## Development roadmap

The following are proposed directions, not shipped features.

- **Foundation:** strengthen backend contracts, error handling, portable configuration and regression tests.
- **Desktop:** develop a native graphical workspace while preserving the CLI.
- **Development tools:** investigate OpenCode and Kilo integration, source browsing and controlled project tools.
- **Architecture research:** explore DragonBridge ARM64 integration, safe ELF inspection and additional GPU backends.
- **Local companions:** investigate optional companion interfaces using local models with explicit user-controlled permissions.
- **Distribution:** establish reproducible builds, release artifacts, supported platforms and contributor documentation.

## Contributing and licensing

Development is led by HenricHuntsman. Discussions, reproducible bug reports and focused pull requests are welcome for review.

Include the commit hash, operating system, backend, model configuration, reproduction steps and relevant logs. Keep changes small, test them and avoid committing private data or model weights.

This repository is publicly visible, but a dedicated license file has not yet been established in the inspected tree. Public visibility alone does not grant an open-source license. Licensing must be clarified by the maintainer before redistribution or reuse of Studio code.

The upstream [llm.asm](https://github.com/alesha-pro/llm.asm) project is identified in the development record as MIT-licensed. Preserve applicable upstream copyright notices and license terms; model weights and other dependencies may have separate licenses.

---

**DragonNova Studio — an independent local AI development environment in the making.**
