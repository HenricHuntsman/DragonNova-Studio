"""Unit tests for DragonNova Studio. Run: python3 -m pytest tests/ -q  (or python3 tests/test_studio.py)"""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import specs
import studio


def test_specs_detect():
    sp = specs.detect()
    for k in ("cpu_model", "nproc", "ram_gib", "gpu", "os", "threads"):
        assert k in sp, k
    assert sp["nproc"] >= 1 and sp["threads"] >= 1


def test_argparse_version():
    assert studio.main(["--version"]) == 0


def test_argparse_list_models():
    # should not crash even if ollama is down
    assert studio.main(["--list-models"]) == 0


def test_doctor_runs():
    assert studio.main(["--doctor"]) in (0, 1)


def test_studio_defaults():
    s = studio.Studio()
    assert s.backend in ("cpu", "gpu", "ollama")
    assert s.max_tokens >= 1 and s.threads >= 1
    assert isinstance(s.messages, list)


def test_json_one_shot_cpu():
    # one-shot json should emit a single valid JSON line
    import subprocess
    here = os.path.dirname(__file__)
    root = os.path.abspath(os.path.join(here, ".."))
    r = subprocess.run([sys.executable, os.path.join(root, "studio.py"),
                        "--json", "-b", "cpu", "-n", "4", "Hello"],
                       capture_output=True, text=True, timeout=120)
    line = [l for l in r.stdout.splitlines() if l.startswith("{")][-1]
    d = json.loads(line)
    assert d["backend"] == "cpu" and "text" in d


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fail = 0
    for fn in fns:
        try:
            fn(); print(f"PASS {fn.__name__}")
        except Exception:
            fail += 1; print(f"FAIL {fn.__name__}"); traceback.print_exc()
    print(f"\n{len(fns)-fail}/{len(fns)} passed")
    sys.exit(1 if fail else 0)