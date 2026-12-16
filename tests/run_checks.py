"""All the test evidence for Milestone 3, in one run.

python tests/run_checks.py                          test the app code on this computer
python tests/run_checks.py --url https://my-app...  send the parity pictures to the live site

The results are printed and saved in results/.
"""
import argparse
import io
import json
import mimetypes
import platform
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "results"
PARITY, UNSEEN = ROOT / "samples" / "parity", ROOT / "samples" / "unseen"


def send_local(name, data):
    from app import app
    form = {} if name is None else {"picture": (io.BytesIO(data), name)}
    reply = app.test_client().post("/api/check", data=form, content_type="multipart/form-data")
    return reply.status_code, reply.get_json()


def send_to(url):
    def send(name, data):
        edge = uuid.uuid4().hex
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        head = f'--{edge}\r\nContent-Disposition: form-data; name="picture"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'
        body = head.encode() + data + f"\r\n--{edge}--\r\n".encode()
        call = urllib.request.Request(url.rstrip("/") + "/api/check", body,
                                      {"Content-Type": f"multipart/form-data; boundary={edge}"})
        try:
            with urllib.request.urlopen(call, timeout=180) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")
    return send


def parity(send):
    print("\nPARITY: notebook against app")
    rows = []
    for item in json.loads((PARITY / "notebook.json").read_text(encoding="utf-8")):
        start = time.perf_counter()
        status, reply = send(item["file"], (PARITY / item["file"]).read_bytes())
        seconds = time.perf_counter() - start
        assert status == 200, reply
        gap = max(abs(reply["probabilities"][k] - v) for k, v in item["probabilities"].items())
        rows.append({"file": item["file"], "true_label": item["true_label"], "notebook": item["probabilities"],
                     "app": reply["probabilities"], "largest_gap": gap, "seconds": seconds, "pass": gap < 0.005})
        print(f"  {item['file']:<15} P(FAKE) notebook {item['probabilities']['FAKE']:.4f}  app {reply['probabilities']['FAKE']:.4f}"
              f"  gap {gap:.6f}  {'same' if gap < 0.005 else 'DIFFERENT'}")
    return rows


def unseen():
    """Name the files real_... or ai_... so the script knows the right answer."""
    from app import detector
    from detector import open_picture
    print("\nUNSEEN: pictures that are not from CIFAKE")
    rows = []
    for path in sorted(p for p in UNSEEN.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")):
        start = path.name.lower()
        truth = "REAL" if start.startswith("real") else "FAKE" if start.startswith("ai") else None
        status, reply = send_local(path.name, path.read_bytes())
        if status != 200:
            print(f"  {path.name}: {reply['error']}")
            continue
        picture = open_picture(path.read_bytes())
        direct = detector.check(picture, shrink=False)  # what happens without the 32 x 32 step
        rows.append({"file": path.name, "size": list(picture.size), "true_label": truth, "label": reply["label"],
                     "verdict": reply["verdict"], "confidence": reply["confidence"],
                     "correct": None if truth is None else reply["label"] == truth,
                     "without_shrinking": {"label": direct["label"], "confidence": direct["confidence"]}})
        print(f"  {path.name:<28} true {truth or '?':<5} app {reply['verdict']:<7}({reply['label']} {reply['confidence']:.1%})"
              f"  without 32 px step: {direct['label']} {direct['confidence']:.1%}")
    if len(rows) < 3:
        print(f"  Only {len(rows)} found. Put at least three in samples/unseen, named real_... or ai_...")
    return rows


def invalid():
    print("\nINVALID: each one needs a message, not a crash")

    def picture(size, kind="JPEG"):
        buffer = io.BytesIO()
        Image.effect_noise(size, 60).convert("RGB").save(buffer, kind)
        return buffer.getvalue()

    cases = [
        ("No file chosen", None, b"", 400),
        ("Text file", "notes.txt", b"this is not a picture", 400),
        ("Text file renamed to .jpg", "notes.jpg", b"this is not a picture", 400),
        ("Empty .png file", "empty.png", b"", 400),
        ("First half of a JPG", "half.jpg", (lambda d: d[: len(d) // 2])(picture((400, 300))), 400),
        ("GIF picture", "moving.gif", picture((64, 64), "GIF"), 400),
        ("Picture of 16 x 16 pixels", "tiny.png", picture((16, 16), "PNG"), 400),
        ("File over 10 MB", "large.jpg", b"\0" * (11 * 1024 * 1024), 413),
    ]
    rows = []
    for title, name, data, expected in cases:
        status, reply = send_local(name, data)
        ok = status == expected and bool(reply.get("error"))
        rows.append({"input": title, "status": status, "message": reply.get("error"), "pass": ok})
        print(f"  {title:<28}{status}  {reply.get('error')}{'' if ok else '  <-- UNEXPECTED'}")
    good = json.loads((PARITY / "notebook.json").read_text(encoding="utf-8"))[0]["file"]
    still_works = send_local(good, (PARITY / good).read_bytes())[0] == 200
    print("  A normal picture afterwards:", "works" if still_works else "FAILS")
    return {"cases": rows, "still_works": still_works}


def cpu_name():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except (ImportError, OSError):
        return platform.processor() or platform.machine()


def timing(runs=30):
    name = json.loads((PARITY / "notebook.json").read_text(encoding="utf-8"))[0]["file"]
    data = (PARITY / name).read_bytes()
    for _ in range(3):  # the first runs are slower and are not counted
        send_local(name, data)
    model, whole = [], []
    for _ in range(runs):
        start = time.perf_counter()
        _, reply = send_local(name, data)
        whole.append((time.perf_counter() - start) * 1000)
        model.append(reply["model_ms"])
    row = {"cpu": cpu_name(), "system": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
           "runs": runs, "model_median_ms": statistics.median(model), "model_slowest_ms": max(model),
           "request_median_ms": statistics.median(whole), "request_slowest_ms": max(whole)}
    print(f"\nTIME on {row['cpu']}, {row['system']}, {runs} runs")
    print(f"  Model only:    median {row['model_median_ms']:.1f} ms, slowest {row['model_slowest_ms']:.1f} ms")
    print(f"  Whole request: median {row['request_median_ms']:.1f} ms, slowest {row['request_slowest_ms']:.1f} ms")
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="address of the live site")
    url = parser.parse_args().url
    RESULTS.mkdir(exist_ok=True)
    if url:
        report, file = {"url": url, "parity": parity(send_to(url))}, RESULTS / "live.json"
        print("  Seconds per request:", ", ".join(f"{row['seconds']:.2f}" for row in report["parity"]))
        passed = all(row["pass"] for row in report["parity"])
    else:
        report = {"parity": parity(send_local), "unseen": unseen(), "invalid": invalid(), "timing": timing()}
        file = RESULTS / "local.json"
        passed = (all(row["pass"] for row in report["parity"] + report["invalid"]["cases"])
                  and report["invalid"]["still_works"])
    file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\n{'PARITY AND ERROR CHECKS PASSED' if passed else 'SOMETHING FAILED, see above'}. Saved to {file.relative_to(ROOT)}")
    sys.exit(0 if passed else 1)
