# Astral Age Sprint — entrypoint (make.fun program/v1).
# Standard library only. Copies the pre-built keyframes sheet
# (keyframes.jpg, made from video.mp4 by build_video.py with the exact
# commands from the bounty rules) to /output/entry.png and prints it.
# Before copying it verifies the sheet against the house gate, so a
# bad build fails loudly here instead of shipping a bad entry: the
# sheet must exist, be a JPEG of at most 1024x1024 pixels and at most
# 1 MiB, and the copy must be byte-for-byte identical.
import os
import shutil
import struct

MAX_BYTES = 1048576
MAX_DIM = 1024


def jpeg_size(path):
    """Read a JPEG's pixel dimensions from its SOF marker (stdlib only)."""
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:2] != b"\xff\xd8":
        raise ValueError("keyframes.jpg is not a JPEG")
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError("bad JPEG marker")
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0/1/2: height, width
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + length
    raise ValueError("no SOF marker in keyframes.jpg")


here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "keyframes.jpg")
if not os.path.isfile(src):
    raise FileNotFoundError("keyframes.jpg missing: run build_video.py first")
if os.path.getsize(src) > MAX_BYTES:
    raise ValueError("keyframes.jpg is over the 1 MiB gate")
width, height = jpeg_size(src)
if width > MAX_DIM or height > MAX_DIM:
    raise ValueError(f"keyframes.jpg is {width}x{height}, over the 1024 gate")

out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
shutil.copyfile(src, out)
if open(src, "rb").read() != open(out, "rb").read():
    raise ValueError("entry.png copy differs from keyframes.jpg")
print(out)
