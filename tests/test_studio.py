"""Unit tests for DragonNova Studio. Run: python3 -m pytest tests/ -q  (or python3 tests/test_studio.py)"""
import os, sys, json
from unittest import SkipTest
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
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


def test_missing_ollama():
    output = StringIO()
    with patch("subprocess.run", side_effect=FileNotFoundError), redirect_stdout(output):
        assert studio.main(["--list-models"]) == 0
    assert "missing from PATH" in output.getvalue()


def test_json_output_contract():
    output = StringIO()
    with patch.object(studio.Studio, "generate", return_value=("ok", "fixture")), redirect_stdout(output):
        assert studio.main(["--json", "-b", "cpu", "Hello"]) == 0
    assert json.loads(output.getvalue()) == {"backend": "cpu", "text": "ok", "stats": "fixture"}


def test_native_model_and_failure_status():
    import subprocess
    output = StringIO()
    failed = subprocess.CompletedProcess([], 7, "partial", "model failed")
    with patch.object(studio.specs, "detect", return_value={"threads": 1}), \
            patch("subprocess.run", return_value=failed) as run, redirect_stdout(output):
        assert studio.main(["--json", "-b", "cpu", "-m", "my weights.asmbin", "Hello"]) == 1
    assert run.call_args.args[0][2] == os.path.abspath("my weights.asmbin")
    assert "cpu exited 7" in json.loads(output.getvalue())["error"]
    assert studio.Studio().native_model == studio.MODEL


def test_gpu_error_after_partial_output():
    import subprocess
    s = studio.Studio()
    s.native_model = "/tmp/fixture.asmbin"
    s.GPU_CHAT = __file__
    failed = subprocess.CompletedProcess([], 2, "gpu> partial", "failed")
    with patch("subprocess.run", return_value=failed) as run:
        text, reason = s.gen_gpu("hello")
    assert run.call_args.kwargs["env"]["DRAGONNOVA_MODEL"] == s.native_model
    assert text is None and "gpu exited 2" in reason


def test_multiline_gpu_reply():
    import subprocess
    s = studio.Studio()
    s.GPU_CHAT = __file__
    result = subprocess.CompletedProcess([], 0, "banner\ngpu> one\ntwo\n", "")
    with patch("subprocess.run", return_value=result):
        text, _ = s.gen_gpu("hello")
    assert text == "one\ntwo"


def test_ollama_error_contract():
    from io import BytesIO
    response = BytesIO(b'{"error":"model unavailable"}')
    output = StringIO()
    with patch("urllib.request.urlopen", return_value=response), redirect_stdout(output):
        assert studio.main(["--json", "-m", "example", "hello"]) == 1
    assert "model unavailable" in json.loads(output.getvalue())["error"]


def test_incomplete_stream_does_not_enter_history():
    from io import BytesIO
    s = studio.Studio()
    for data in (b'{"message":{"content":"part"}}', b'invalid', b'{"error":"failed"}'):
        with patch("urllib.request.urlopen", return_value=BytesIO(data)), redirect_stdout(StringIO()):
            text, reason = s.gen_ollama("hello")
        assert text is None and reason.startswith("ollama:")
        assert not s.messages


def test_completed_stream_preserves_history():
    from io import BytesIO
    s = studio.Studio()
    response = BytesIO(b'{"message":{"content":"ok"},"done":true}')
    with patch("urllib.request.urlopen", return_value=response), redirect_stdout(StringIO()):
        text, _ = s.gen_ollama("hello")
    assert text == "ok" and len(s.messages) == 2


def test_json_one_shot_cpu():
    if not os.path.isfile(studio.ENGINE) or not os.path.isfile(studio.MODEL):
        raise SkipTest("Set DRAGONNOVA_ENGINE and DRAGONNOVA_MODEL for CPU inference")
    # one-shot json should emit a single valid JSON line
    import subprocess
    here = os.path.dirname(__file__)
    root = os.path.abspath(os.path.join(here, ".."))
    r = subprocess.run([sys.executable, os.path.join(root, "studio.py"),
                        "--json", "-b", "cpu", "-n", "4", "Hello"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr or r.stdout
    d = json.loads(r.stdout)
    assert d["backend"] == "cpu" and "text" in d


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fail = skipped = 0
    for fn in fns:
        try:
            fn(); print(f"PASS {fn.__name__}")
        except SkipTest as reason:
            skipped += 1
            print(f"SKIP {fn.__name__}: {reason}")
        except Exception:
            fail += 1; print(f"FAIL {fn.__name__}"); traceback.print_exc()
    print(f"\n{len(fns)-fail-skipped}/{len(fns)} passed, {skipped} skipped, {fail} failed")
    sys.exit(1 if fail else 0)