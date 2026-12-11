"""The repository's social preview, assets/social-preview.png, drawn from the English banner.

GitHub shows this picture when a link to the repository is shared. It is the banner
assets/banner-en.svg (written by tools/readme.py from the results) rendered at 1280 x 640 by a
headless Chrome or Chromium, so its numbers are the front page's. The PNG carries the SHA-256 of
the banner it was drawn from in a tEXt chunk; --check (and tests/test_readme.py) fail when the
banner has changed since, so the picture cannot fall behind the page.

    python3 -I tools/social_preview.py            # draw it (needs Chrome or Chromium; CHROME=path)
    python3 -I tools/social_preview.py --check    # is it drawn from the current banner?

The picture is uploaded by hand: Settings, General, Social preview. Standard library only.
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANNER = os.path.join(ROOT, "assets", "banner-en.svg")
PNG = os.path.join(ROOT, "assets", "social-preview.png")
WIDTH, HEIGHT = 1280, 640
KEY = b"banner-sha256"
BROWSERS = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome")


def banner_hash(path: str = BANNER) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def chunks(data: bytes):
    """(type, body) of every chunk of a PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    i = 8
    while i < len(data):
        (n,) = struct.unpack(">I", data[i:i + 4])
        yield data[i + 4:i + 8], data[i + 8:i + 8 + n]
        i += 12 + n


def info(data: bytes) -> dict:
    """The size of a picture and the banner hash it carries."""
    out = {"width": None, "height": None, "banner": None}
    for kind, body in chunks(data):
        if kind == b"IHDR":
            out["width"], out["height"] = struct.unpack(">II", body[:8])
        elif kind == b"tEXt" and body.split(b"\0", 1)[0] == KEY:
            out["banner"] = body.split(b"\0", 1)[1].decode("ascii")
    return out


def with_text(data: bytes, key: bytes, value: str) -> bytes:
    """The PNG with one tEXt chunk key=value right after its header (any old one dropped)."""
    body = key + b"\0" + value.encode("ascii")
    chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body))
    out, i = [data[:8]], 8
    for kind, b in chunks(data):
        raw = data[i:i + 12 + len(b)]
        i += 12 + len(b)
        if kind == b"tEXt" and b.split(b"\0", 1)[0] == key:
            continue
        out.append(raw)
        if kind == b"IHDR":
            out.append(chunk)
    return b"".join(out)


def browser() -> str:
    exe = os.environ.get("CHROME") or next((p for p in map(shutil.which, BROWSERS) if p), None)
    if not exe:
        sys.exit("no Chrome or Chromium found: set CHROME to its path")
    return exe


def draw() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        shot = os.path.join(tmp, "shot.png")
        subprocess.run([browser(), "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=1", f"--window-size={WIDTH},{HEIGHT}",
                        "--default-background-color=ffffffff", f"--screenshot={shot}",
                        "file://" + BANNER], check=True, capture_output=True)
        with open(shot, "rb") as f:
            data = f.read()
    got = info(data)
    if (got["width"], got["height"]) != (WIDTH, HEIGHT):
        sys.exit(f"the browser drew {got['width']} x {got['height']}, not {WIDTH} x {HEIGHT}")
    with open(PNG, "wb") as f:
        f.write(with_text(data, KEY, banner_hash()))
    print(f"wrote {os.path.relpath(PNG, ROOT)} from {os.path.relpath(BANNER, ROOT)}")


def check() -> bool:
    with open(PNG, "rb") as f:
        got = info(f.read())
    ok = (got["width"], got["height"]) == (WIDTH, HEIGHT) and got["banner"] == banner_hash()
    if not ok:
        print(f"{os.path.relpath(PNG, ROOT)} is not drawn from the current banner: run tools/social_preview.py")
    return ok


if __name__ == "__main__":
    if "--check" in sys.argv[1:]:
        sys.exit(0 if check() else 1)
    draw()
