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
        self.specs = specs.detect()
        self.threads = int(os.environ.get("DRAGONNOVA_THREADS", self.specs["threads"]))
        self.max_tokens = 64
        self.history = []
        # backend: "cpu" (pure-asm Qwen engine) or "ollama" (any HuggingFace GGUF)
        self.backend = os.environ.get("DRAGONNOVA_BACKEND", "cpu")
        self.ollama_model = os.environ.get("DRAGONNOVA_OLLAMA_MODEL", "dragonbridge-dbg6:latest")

    # ---- ollama backend (any HuggingFace GGUF model, GPU + RAM) ----
    def gen_ollama(self, prompt):
        import json, urllib.request
        body = json.dumps({"model": self.ollama_model, "prompt": prompt,
                           "stream": False,
                           "options": {"num_predict": self.max_tokens,
                                       "num_thread": self.threads}}).encode()
        try:
            req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                         data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
        except Exception as e:
            return None, f"ollama: {e}"
        text = (d.get("response") or "").strip()
        n = d.get("eval_count", 0); dur = d.get("eval_duration", 0) / 1e9
        stats = f"{n/max(dur,1e-9):.1f} tok/s · {self.ollama_model}" if dur else self.ollama_model
        return text, stats

    # ---- engine call ----
    def generate(self, prompt):
        if self.backend == "ollama":
            return self.gen_ollama(prompt)
        cmd = [ENGINE, "-m", MODEL, "-t", str(self.threads), "-n", str(self.max_tokens), "--raw", "-p", prompt]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except FileNotFoundError:
            return None, f"engine not found: {ENGINE}"
        except subprocess.TimeoutExpired:
            return None, "generation timed out"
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
            cmd = [ENGINE, "-m", MODEL, "-t", str(t), "-n", "32", "--raw", "-p", "Hello"]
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
            print(f"{C.grey}  /backend NAME   cpu (asm Qwen) | ollama (any HF GGUF){C.reset}")
            print(f"{C.grey}  /model NAME     pick model (ollama: e.g. llama3.1:8b){C.reset}")
            print(f"{C.grey}  /pull NAME      download a HF model via ollama{C.reset}")
            print(f"{C.grey}  /threads N      set CPU threads (default {self.threads}){C.reset}")
            print(f"{C.grey}  /tokens N       set max generated tokens (default {self.max_tokens}){C.reset}")
            print(f"{C.grey}  /clear          clear the screen{C.reset}")
            print(f"{C.grey}  /quit           exit{C.reset}")
            return True
        if c == "/backend" and len(parts) > 1:
            name = parts[1].lower()
            if name not in ("cpu", "ollama"):
                print(f"{C.red}  backend must be cpu or ollama{C.reset}"); return True
            self.backend = name
            if name == "ollama":
                print(f"{C.gold}  backend = ollama · model = {self.ollama_model} · GPU+{self.specs['ram_gib']}GiB RAM{C.reset}")
            else:
                print(f"{C.gold}  backend = cpu · {os.path.basename(MODEL)} · {self.threads} threads{C.reset}")
            return True
        if c == "/model" and len(parts) > 1:
            self.ollama_model = " ".join(parts[1:])
            self.backend = "ollama"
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
            else:
                print(f"{C.teal}engine {C.reset} {ENGINE}")
                print(f"{C.teal}model  {C.reset} {MODEL}")
            print(f"{C.teal}threads{C.reset} {self.threads}   {C.teal}tokens{C.reset} {self.max_tokens}")
            print(f"{C.grey}host: {sp['cpu_model']} {sp['nproc']}T AVX2={sp['avx2']} FMA={sp['fma']} "
                  f"{sp['ram_gib']}GiB | {sp['gpu']} sm120={sp['gpu_sm120']} {sp['vram_mib']} driver {sp['driver']} | {sp['os']}{C.reset}")
            return True
        if c == "/threads" and len(parts) > 1:
            self.threads = max(1, int(parts[1])); print(f"{C.grey}threads = {self.threads}{C.reset}"); return True
        if c == "/tokens" and len(parts) > 1:
            self.max_tokens = max(1, int(parts[1])); print(f"{C.grey}max_tokens = {self.max_tokens}{C.reset}"); return True
        if c == "/clear":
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
              else f"cpu · {os.path.basename(MODEL)}")
        print(f"{C.grey}  backend={be} · threads={self.threads} · type /help, /quit to exit{C.reset}\n")

    def run(self):
        self.banner()
        while True:
            try:
                line = input(f"{C.bg}{C.teal} {C.reset}{C.teal}you{C.reset}{C.bg} {C.reset}").strip()
            except (EOFError, KeyboardInterrupt):
                print(f"\n{C.grey}bye.{C.reset}"); return
            if not line:
                continue
            r = self.cmd(line)
            if r is False:
                print(f"{C.grey}bye.{C.reset}"); return
            if r is True:
                continue
            # treat as a prompt
            print(f"{C.grey}  ... generating{C.reset}", end="\r")
            text, stats = self.generate(line)
            print(" " * 20, end="\r")
            if text is None:
                print(f"{C.red}  error: {stats}{C.reset}"); continue
            print(f"{C.gold}nova{C.reset} {text}")
            if stats:
                print(f"{C.grey}  [{stats}]{C.reset}")
            print()


if __name__ == "__main__":
    Studio().run()