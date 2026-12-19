#!/usr/bin/env python3
"""
DragonNova Studio — a clean, modern interface for the DragonNova-LLM engine.

New code, new interface. The low-level assembly engine (asm-llm) is used as a
headless backend; this is the front-end. No clutter, no permanent diagnostics,
just a focused chat workspace with an optional status line.

Run:  ./studio
Keys: type a message + Enter to send.  /help /models /threads N /clear /quit
"""
import os
import re
import sys
import shlex
import types
import subprocess
import readline  # line editing + history (stdlib)

# ---- DragonNova palette (turquoise / graphite) ----
C = types.SimpleNamespace(
    reset="\033[0m", bold="\033[1m", dim="\033[2m",
    teal="\033[38;2;64;224;208m", teal_dim="\033[38;2;40;140;130m",
    grey="\033[38;2;120;130;140m", white="\033[38;2;235;240;245m",
    gold="\033[38;2;255;200;90m", red="\033[38;2;255;110;110m",
    bg="\033[48;2;24;28;34m",
)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
import specs  # system profile detection (this machine)

ENGINE = os.environ.get("DRAGONNOVA_ENGINE", os.path.join(HERE, "..", "DragonNova-LLM", "build", "asm-llm"))
MODEL = os.environ.get("DRAGONNOVA_MODEL", os.path.join(HERE, "..", "DragonNova-LLM", "models", "qwen3-0.6b-q8_0.asmbin"))


class Studio:
    def __init__(self):
        self.native_model = MODEL
        self.specs = specs.detect()
        self.threads = int(os.environ.get("DRAGONNOVA_THREADS", self.specs["threads"]))
        self.max_tokens = 64
        self.temp = float(os.environ.get("DRAGONNOVA_TEMP", "0"))
        self.topk = int(os.environ.get("DRAGONNOVA_TOPK", "0"))
        self.json = False
        self.messages = []          # multi-turn chat history (ollama)
        self.system = os.environ.get("DRAGONNOVA_SYSTEM", "")
        self.history = []
        # backend: "cpu" (pure-asm Qwen engine) or "ollama" (any HuggingFace GGUF)
        self.backend = os.environ.get("DRAGONNOVA_BACKEND", "cpu")
        self.ollama_model = os.environ.get("DRAGONNOVA_OLLAMA_MODEL", "dragonbridge-dbg6:latest")

    # ---- ollama backend (any HuggingFace GGUF model, GPU + RAM) ----
    # Uses /api/chat with the full message history => real multi-turn context.
    def gen_ollama(self, prompt, stream=True):
        import json, urllib.request
        msgs = list(self.messages)
        if self.system:
            msgs = [{"role": "system", "content": self.system}] + msgs
        msgs = msgs + [{"role": "user", "content": prompt}]
        body = json.dumps({"model": self.ollama_model, "messages": msgs,
                           "stream": stream,
                           "options": {"num_predict": self.max_tokens,
                                       "num_thread": self.threads}}).encode()
        try:
            req = urllib.request.Request("http://127.0.0.1:11434/api/chat",
                                         data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                if not stream:
                    d = json.loads(r.read())
                    if d.get("error"):
                        return None, f"ollama: {d['error']}"
                    if not isinstance((d.get("message") or {}).get("content"), str):
                        return None, "ollama: missing message content"
                    text = ((d.get("message") or {}).get("content") or "").strip()
                    n = d.get("eval_count", 0); dur = d.get("eval_duration", 0) / 1e9
                    stats = f"{n/max(dur,1e-9):.1f} tok/s · {self.ollama_model}" if dur else self.ollama_model
                    self.messages.append({"role": "user", "content": prompt})
                    self.messages.append({"role": "assistant", "content": text})
                    return text, stats
                # streaming: print tokens as they arrive
                buf = []; n = 0; dur = 0.0
                done = False
                for raw in r:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                    except ValueError:
                        return None, "ollama: invalid stream data"
                    if d.get("error"):
                        return None, f"ollama: {d['error']}"
                    piece = (d.get("message") or {}).get("content", "")
                    if piece:
                        buf.append(piece); print(piece, end="", flush=True)
                    if d.get("done"):
                        done = True
                        n = d.get("eval_count", 0); dur = d.get("eval_duration", 0) / 1e9
                print()
                if not done:
                    return None, "ollama: incomplete generation stream"
                stats = f"{n/max(dur,1e-9):.1f} tok/s · {self.ollama_model}" if dur else self.ollama_model
                text = "".join(buf).strip()
                self.messages.append({"role": "user", "content": prompt})
                self.messages.append({"role": "assistant", "content": text})
                return text, stats
        except Exception as e:
            return None, f"ollama: {e}"

    # ---- GPU backend (pure-asm SM120 path via gpu_chat.py) ----
    GPU_CHAT = os.environ.get("DRAGONNOVA_GPU_CHAT",
                              os.path.join(HERE, "..", "DragonNova-LLM", "00-engine",
                                           "spike-sm120", "gpu_chat.py"))

    def gen_gpu(self, prompt):
        env = dict(os.environ, DRAGONNOVA_MODEL=self.native_model, GEN=str(self.max_tokens),
                   TEMP=str(self.temp), TOPK=str(self.topk))
        if not os.path.exists(self.GPU_CHAT):
            return None, (f"gpu backend not built: {self.GPU_CHAT}\n"
                          f"  build it once: cd DragonNova-LLM/00-engine/spike-sm120 && ./run-all.sh")
        try:
            r = subprocess.run([sys.executable, self.GPU_CHAT, prompt],
                               capture_output=True, text=True, timeout=300, env=env)
        except FileNotFoundError:
            return None, f"gpu_chat not found: {self.GPU_CHAT}"
        except subprocess.TimeoutExpired:
            return None, "gpu generation timed out"
        except OSError as exc:
            return None, f"gpu: {exc}"
        if r.returncode:
            return None, f"gpu exited {r.returncode}: {(r.stderr or '').strip()[-200:]}"
        _, marker, reply = ("\n" + (r.stdout or "")).partition("\ngpu> ")
        if marker:
            return reply.strip(), f"GPU SM120 · {os.path.basename(self.native_model)}"
        return None, (r.stderr or r.stdout or "gpu: no output")[-200:]

    # ---- engine call ----
    def generate(self, prompt):
        if self.backend == "ollama":
            return self.gen_ollama(prompt, stream=not self.json)
        if self.backend == "gpu":
            return self.gen_gpu(prompt)
        cmd = [ENGINE, "-m", self.native_model, "-t", str(self.threads), "-n", str(self.max_tokens), "--raw", "-p", prompt]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except FileNotFoundError:
            return None, f"engine not found: {ENGINE}"
        except subprocess.TimeoutExpired:
            return None, "generation timed out"
        except OSError as exc:
            return None, f"cpu: {exc}"
        if r.returncode:
            return None, f"cpu exited {r.returncode}: {(r.stderr or '').strip()[-200:]}"
        out = (r.stdout or "").strip()
        stats = ""
        for line in (r.stderr or "").splitlines():
            if "decode" in line:
                stats = line.split("]", 1)[-1].strip()
        return out, stats

    # ---- benchmark: sweep thread counts, pick the best ----
    def bench(self):
        import time
        cands = sorted({1, 2, 4, 6, 8, self.specs["nproc"]} - {0})
        print(f"{C.teal}  benchmarking {len(cands)} thread counts on {self.specs['cpu_model']}{C.reset}")
        results = []
        for t in cands:
            cmd = [ENGINE, "-m", self.native_model, "-t", str(t), "-n", "32", "--raw", "-p", "Hello"]
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            except Exception:
                continue
            tps = None
            for line in (r.stderr or "").splitlines():
                m = re.search(r"\(([0-9.]+) tok/s", line)
                if m and "decode" in line:
                    tps = float(m.group(1))
            results.append((t, tps))
            if tps is not None:
                bar = "#" * int(tps / 3)
                print(f"   threads={t:<2} {tps:6.2f} tok/s  {C.teal_dim}{bar}{C.reset}")
        valid = [(t, v) for t, v in results if v]
        if not valid:
            print(f"{C.red}  no results{C.reset}"); return
        best_t, best_v = max(valid, key=lambda x: x[1])
        self.threads = best_t
        print(f"{C.gold}  best: {best_t} threads @ {best_v:.2f} tok/s (applied){C.reset}\n")

    # ---- commands ----
    def cmd(self, line):
        parts = line.split()
        c = parts[0].lower()
        if c in ("/quit", "/q", "/exit"):
            return False
        if c == "/bench":
            self.bench(); return True
        if c == "/help":
            self.banner()
            print(f"{C.grey}  /help           show this help{C.reset}")
            print(f"{C.grey}  /bench          sweep thread counts, auto-pick fastest{C.reset}")
            print(f"{C.grey}  /models         show backend + model + host{C.reset}")
            print(f"{C.grey}  /backend NAME   cpu (asm Qwen) | gpu (SM120) | ollama (HF GGUF){C.reset}")
            print(f"{C.grey}  /model NAME     pick model (ollama: e.g. llama3.1:8b){C.reset}")
            print(f"{C.grey}  /pull NAME      download a HF model via ollama{C.reset}")
            print(f"{C.grey}  /threads N      set CPU threads (default {self.threads}){C.reset}")
            print(f"{C.grey}  /tokens N       set max generated tokens (default {self.max_tokens}){C.reset}")
            print(f"{C.grey}  /temp F         sampling temperature (gpu backend, 0=greedy){C.reset}")
            print(f"{C.grey}  /topk N         top-k sampling (gpu backend, 0=off){C.reset}")
            print(f"{C.grey}  /history        show conversation turns{C.reset}")
            print(f"{C.grey}  /save FILE      save conversation to a file{C.reset}")
            print(f"{C.grey}  /version        show version{C.reset}")
            print(f"{C.grey}  /clear          clear the screen{C.reset}")
            print(f"{C.grey}  /quit           exit{C.reset}")
            print(f"{C.grey}  one-shot:       ./studio -p \"your prompt\"{C.reset}")
            return True
        if c == "/backend" and len(parts) > 1:
            name = parts[1].lower()
            if name not in ("cpu", "ollama", "gpu"):
                print(f"{C.red}  backend must be cpu, ollama or gpu{C.reset}"); return True
            self.backend = name
            if name == "ollama":
                print(f"{C.gold}  backend = ollama · model = {self.ollama_model} · GPU+{self.specs['ram_gib']}GiB RAM{C.reset}")
            elif name == "gpu":
                print(f"{C.gold}  backend = gpu · pure-asm SM120 · {os.path.basename(self.native_model)}{C.reset}")
            else:
                print(f"{C.gold}  backend = cpu · {os.path.basename(self.native_model)} · {self.threads} threads{C.reset}")
            return True
        if c == "/model" and len(parts) > 1:
            self.ollama_model = " ".join(parts[1:])
            self.backend = "ollama"
            self.messages = []
            print(f"{C.gold}  model = {self.ollama_model} (ollama backend){C.reset}"); return True
        if c == "/pull" and len(parts) > 1:
            m = " ".join(parts[1:])
            print(f"{C.grey}  pulling {m} via ollama ...{C.reset}")
            r = subprocess.run(["ollama", "pull", m])
            print(f"{C.grey}  done (rc={r.returncode}){C.reset}"); return True
        if c == "/models":
            sp = self.specs
            print(f"{C.teal}backend{C.reset} {self.backend}")
            if self.backend == "ollama":
                print(f"{C.teal}model  {C.reset} {self.ollama_model} (HuggingFace GGUF, GPU + {sp['ram_gib']}GiB RAM)")
            elif self.backend == "gpu":
                print(f"{C.teal}engine {C.reset} {self.GPU_CHAT} (pure-asm SM120)")
                print(f"{C.teal}model  {C.reset} {self.native_model}")
            else:
                print(f"{C.teal}engine {C.reset} {ENGINE}")
                print(f"{C.teal}model  {C.reset} {self.native_model}")
            print(f"{C.teal}threads{C.reset} {self.threads}   {C.teal}tokens{C.reset} {self.max_tokens}")
            print(f"{C.grey}host: {sp['cpu_model']} {sp['nproc']}T AVX2={sp['avx2']} FMA={sp['fma']} "
                  f"{sp['ram_gib']}GiB | {sp['gpu']} sm120={sp['gpu_sm120']} {sp['vram_mib']} driver {sp['driver']} | {sp['os']}{C.reset}")
            return True
        if c == "/threads" and len(parts) > 1:
            try:
                self.threads = max(1, int(parts[1]))
            except ValueError:
                print(f"{C.red}  threads must be an integer{C.reset}"); return True
            print(f"{C.grey}threads = {self.threads}{C.reset}"); return True
        if c == "/tokens" and len(parts) > 1:
            try:
                self.max_tokens = max(1, int(parts[1]))
            except ValueError:
                print(f"{C.red}  tokens must be an integer{C.reset}"); return True
            print(f"{C.grey}max_tokens = {self.max_tokens}{C.reset}"); return True
        if c == "/temp" and len(parts) > 1:
            try:
                self.temp = max(0.0, float(parts[1]))
            except ValueError:
                print(f"{C.red}  temp must be a number{C.reset}"); return True
            print(f"{C.grey}temp = {self.temp}{C.reset}"); return True
        if c == "/topk" and len(parts) > 1:
            try:
                self.topk = max(0, int(parts[1]))
            except ValueError:
                print(f"{C.red}  topk must be an integer{C.reset}"); return True
            print(f"{C.grey}topk = {self.topk}{C.reset}"); return True
        if c == "/history":
            for i, (role, msg) in enumerate(self.history, 1):
                print(f"{C.grey}{i:>3} {role}: {msg[:100]}{C.reset}")
            return True
        if c == "/save" and len(parts) > 1:
            path = parts[1]
            with open(path, "w") as f:
                for role, msg in self.history:
                    f.write(f"{role}: {msg}\n")
            print(f"{C.grey}saved {len(self.history)} turns to {path}{C.reset}"); return True
        if c == "/load" and len(parts) > 1:
            path = parts[1]
            self.messages = []
            with open(path) as f:
                for ln in f:
                    if ": " in ln:
                        role, msg = ln.split(": ", 1)
                        if role in ("you", "nova"):
                            self.messages.append({"role": "user" if role == "you" else "assistant",
                                                  "content": msg.rstrip("\n")})
            print(f"{C.grey}loaded {len(self.messages)} messages from {path}{C.reset}"); return True
        if c == "/version":
            print(f"{C.gold}DragonNova Studio v2.1{C.reset} · backends: cpu(asm) + ollama")
            return True
        if c == "/clear":
            self.messages = []
            os.system("clear"); self.banner(); return True
        return None  # not a command -> treat as a prompt

    def banner(self):
        logo = r"""
   ___            ___                        _   _
  |   \ _ _ __ _ / __|___ _ __  __ _ __ _  | \ | |_ __ _   _
  | |) | '_/ _` | (_ / _ \ '  \/ _` / _` | |  \| | '_ \ | | |
  |___/|_| \__,_|\___\___/_|_|_\__,_\__,_| |_|\__|_| .__/ |_| |
                                                     |_|      v2.0
"""
        print(f"{C.bg}{C.teal}{logo}{C.reset}")
        print(f"{C.teal_dim}  DragonNova Studio — native Linux · pure-assembly engine{C.reset}")
        sp = self.specs
        print(f"{C.grey}  {sp['cpu_model']} ({sp['nproc']}T) · {sp['ram_gib']} GiB · "
              f"{sp['gpu']} {sp['gpu_cc']} {sp['vram_mib']} · {sp['os']}{C.reset}")
        be = (f"ollama · {self.ollama_model}" if self.backend == "ollama"
              else f"gpu · {os.path.basename(self.native_model)}" if self.backend == "gpu"
              else f"cpu · {os.path.basename(self.native_model)}")
        print(f"{C.grey}  backend={be} · threads={self.threads} · type /help, /quit to exit{C.reset}\n")

    def run(self, once=None):
        if not self.json:
            self.banner()
        if once is not None:
            return self._turn(once)
        histfile = os.path.expanduser("~/.dragonnova_history")
        try:
            readline.read_history_file(histfile)
            readline.set_history_length(1000)
        except OSError:
            pass
        while True:
            try:
                line = input(f"{C.bg}{C.teal} {C.reset}{C.teal}you{C.reset}{C.bg} {C.reset}").strip()
            except (EOFError, KeyboardInterrupt):
                print(f"\n{C.grey}bye.{C.reset}"); self._save_hist(histfile); return
            if not line:
                continue
            r = self.cmd(line)
            if r is False:
                print(f"{C.grey}bye.{C.reset}"); self._save_hist(histfile); return
            if r is True:
                continue
            self._turn(line)

    def _save_hist(self, path):
        try:
            readline.write_history_file(path)
        except OSError:
            pass

    def _turn(self, line):
        self.history.append(("you", line))
        if not self.json:
            if self.backend == "ollama":
                print(f"{C.gold}nova{C.reset} ", end="", flush=True)
            else:
                print(f"{C.grey}  ... generating{C.reset}", end="\r")
        text, stats = self.generate(line)
        if not self.json and self.backend != "ollama":
            print(" " * 20, end="\r")
        if text is None:
            if self.json:
                import json as _j; print(_j.dumps({"error": stats}))
            else:
                print(f"{C.red}  error: {stats}{C.reset}")
            return 1
        if self.json:
            import json as _j; print(_j.dumps({"backend": self.backend, "text": text, "stats": stats}))
            return
        if self.backend != "ollama":
            print(f"{C.gold}nova{C.reset} {text}")
        self.history.append(("nova", text))
        if stats:
            print(f"{C.grey}  [{stats}]{C.reset}")
        print()


def doctor():
    import urllib.request
    ok = True
    def line(status, name, detail=""):
        nonlocal ok
        mark = {True: f"{C.teal}✓{C.reset}", False: f"{C.red}✗{C.reset}"}[status]
        if not status: ok = False
        print(f"  {mark} {name}" + (f"  {C.grey}{detail}{C.reset}" if detail else ""))
    print(f"{C.bold}DragonNova doctor{C.reset}")
    sp = specs.detect()
    line(True, "host", f"{sp['cpu_model']} ({sp['nproc']}T), {sp['ram_gib']} GiB, {sp['gpu']} {sp['vram_mib']}, {sp['os']}")
    line(os.path.exists(ENGINE), "cpu engine", ENGINE if os.path.exists(ENGINE) else "missing — run `make all` in DragonNova-LLM")
    line(os.path.exists(MODEL), "cpu model", os.path.basename(MODEL) if os.path.exists(MODEL) else "missing")
    # ollama
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=3) as r:
            import json as _j; n = len(_j.loads(r.read()).get("models", []))
        line(True, "ollama server", f"up, {n} models")
    except Exception as e:
        line(False, "ollama server", f"down — run `ollama serve` ({e})")
    # gpu kernels
    gpu_bin = os.path.join(HERE, "..", "DragonNova-LLM", "00-engine", "spike-sm120", "gpu_generate_host")
    line(os.path.exists(gpu_bin), "gpu SM120 path",
         "built" if os.path.exists(gpu_bin) else "not built — cd DragonNova-LLM/00-engine/spike-sm120 && ./run-all.sh")
    print(f"\n  {C.gold}{'all good' if ok else 'some issues above'}{C.reset}")
    return 0 if ok else 1


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(
        prog="dragonnova",
        description="DragonNova Studio — native Linux LLM interface (cpu / gpu SM120 / ollama backends).",
        epilog="Backends: cpu (pure-asm Qwen) · gpu (SM120 PTX) · ollama (any HuggingFace GGUF).")
    p.add_argument("prompt", nargs="*", help="one-shot prompt (omit for interactive)")
    p.add_argument("-p", "--prompt", dest="prompt_opt",
                   help="one-shot prompt (alias for positional)")
    p.add_argument("-b", "--backend", choices=["cpu", "gpu", "ollama"],
                   help="engine backend (default: cpu)")
    p.add_argument("-m", "--model", help="Ollama model name, or an .asmbin path with -b cpu or -b gpu")
    p.add_argument("-n", "--tokens", type=int, help="max generated tokens")
    p.add_argument("-t", "--threads", type=int, help="CPU threads")
    p.add_argument("--temp", type=float, help="sampling temperature (gpu, 0=greedy)")
    p.add_argument("--topk", type=int, help="top-k sampling (gpu, 0=off)")
    p.add_argument("-V", "--version", action="store_true", help="show version and exit")
    p.add_argument("--list-models", action="store_true",
                   help="list available Ollama (HuggingFace) models and exit")
    p.add_argument("--json", action="store_true",
                   help="machine-readable JSON output (one-shot)")
    p.add_argument("--system", help="system prompt / persona (ollama backend)")
    p.add_argument("--doctor", action="store_true",
                   help="check the environment (engine, model, ollama, GPU kernels) and exit")
    a = p.parse_args(argv)

    if a.version:
        print("DragonNova Studio v2.1 · backends: cpu(asm) + gpu(SM120) + ollama(HF GGUF)")
        return 0
    if a.list_models:
        import subprocess as _sp
        print(f"{C.teal}Installed Ollama models:{C.reset}")
        try:
            r = _sp.run(["ollama", "list"], capture_output=True, text=True, timeout=10)
        except FileNotFoundError:
            print("Ollama is not installed or is missing from PATH.")
            return 0
        except _sp.TimeoutExpired:
            print("Ollama did not respond within 10 seconds.", file=sys.stderr)
            return 1
        print(r.stdout or "(ollama not running — start it with: ollama serve)")
        return 0
    if a.doctor:
        return doctor()

    s = Studio()
    s.json = a.json
    if a.backend:      s.backend = a.backend
    if a.model:
        if a.backend in ("cpu", "gpu"):
            s.native_model = os.path.abspath(os.path.expanduser(a.model))
        else:
            s.backend = "ollama"
            s.ollama_model = a.model
    if a.tokens:       s.max_tokens = a.tokens
    if a.threads:      s.threads = a.threads
    if a.temp is not None: s.temp = a.temp
    if a.topk is not None: s.topk = a.topk
    if a.system: s.system = a.system
    once = " ".join(a.prompt) if a.prompt else a.prompt_opt
    return s.run(once=once) or 0


if __name__ == "__main__":
    sys.exit(main())