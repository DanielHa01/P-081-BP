"""Render svg/*.svg to ../../assets/architecture/*.png at 2x with headless Chrome or Edge.

    python docs/architecture/diagrams/render.py            # all diagrams
    python docs/architecture/diagrams/render.py 01-system  # name prefix filter
Env CHROME=<path> overrides browser discovery. Output size = viewBox x 2.
"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "assets" / "architecture"
SCALE = 2
CANDIDATES = [os.environ.get("CHROME", ""), shutil.which("chrome") or "", shutil.which("google-chrome") or "",
              shutil.which("chromium") or "", shutil.which("msedge") or "",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              "/usr/bin/google-chrome", "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def browser():
    for c in CANDIDATES:
        if c and Path(c).exists():
            return c
    sys.exit("No Chrome/Chromium/Edge found; set CHROME=<path>")


def main(argv):
    exe, OUT_DIR = browser(), OUT
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for svg in sorted((HERE / "svg").glob("*.svg")):
        if argv and not any(svg.name.startswith(a) for a in argv):
            continue
        w, h = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg.read_text(encoding="utf-8")).groups())
        out = OUT_DIR / (svg.stem + ".png")
        with tempfile.TemporaryDirectory() as profile:
            html = Path(profile) / "page.html"
            html.write_text(f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0;background:#fbfdff}}img{{display:block;width:{w}px;height:{h}px}}</style><img src="{svg.as_uri()}">', encoding="utf-8")
            subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}",
                            f"--force-device-scale-factor={SCALE}", f"--window-size={w},{h}", f"--screenshot={out}",
                            "--default-background-color=FFFBFDFF", html.as_uri()], check=True, capture_output=True, timeout=120)
        print(f"{out.relative_to(HERE.parent.parent.parent)}  {w*SCALE}x{h*SCALE}")


if __name__ == "__main__":
    main(sys.argv[1:])
