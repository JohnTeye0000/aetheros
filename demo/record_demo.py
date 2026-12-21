"""Record a silent, captioned demo of AetherOS running in QEMU.

    python demo/record_demo.py [--out demo/aetheros-demo.mp4]

Boots the release kernel with a data disk holding a compiled PlainLang program,
types real shell commands through the QEMU monitor (`sendkey`), screenshots the
VGA screen several times a second (`screendump`), adds a caption bar to each
frame and joins them with ffmpeg. Nothing is staged: every frame is the kernel's
own screen.
"""
import argparse
import glob
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
KERNEL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KERNEL, "experiments"))
import aetherbench as ab  # noqa: E402

BIN = os.path.join(KERNEL, "target", "x86_64-unknown-none", "release", "bootimage-aetheros_kernel.bin")
FPS = 4
PORT = 4455
W, H = 1280, 800           # output size: the 720x400 VGA screen scaled up, plus a caption bar
CAPTION_H = 130

KEYS = {" ": "spc", ".": "dot", "-": "minus", "=": "equal", "/": "slash", ",": "comma",
        ":": "shift-semicolon", "_": "shift-minus"}

# (caption, shell command or None, seconds to hold after it)
SCRIPT = [
    ("AetherOS: an x86-64 operating-system kernel written from scratch in Rust, booting in QEMU", None, 7),
    ("cpuinfo: the kernel asks the processor to identify itself (cpuid instruction)", "cpuinfo", 5),
    ("ps: kernel threads, switched preemptively by a 1 kHz timer interrupt", "ps", 4),
    ("A PlainLang program (my English-like language), compiled to native x86-64, running in ring 3. "
     "Its last line divides by zero on purpose: the error is caught exactly as the interpreter reports it",
     "exec demo.axe", 8),
    ("Experiment: 2 CPU-bound + 1 I/O + 1 interactive program under ROUND ROBIN. "
     "Watch lat_p95 (microseconds) for 'wint', the interactive program", "bench all rr", 8),
    ("Same workload, HINT scheduler (priorities from compiler hints): the interactive program "
     "now waits microseconds, not milliseconds", "bench all hint", 8),
    ("Same workload, FAIR scheduler (CFS-style, NO hints): it matches the hint scheduler, "
     "the study's main finding. (Live run: exact numbers vary from the controlled experiments)",
     "bench all fair", 10),
]
END_CARD = ["AetherOS + PlainLang", "Research question: can a compiler's knowledge of a program help the OS schedule it?",
            "Code, data, devlogs and report: github.com/JohnTeye0000/aetheros"]


class Monitor:
    def __init__(self, port):
        for _ in range(100):
            try:
                self.s = socket.create_connection(("127.0.0.1", port), timeout=5)
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError("could not connect to the QEMU monitor")
        self.lock = threading.Lock()
        time.sleep(0.5)
        self.s.recv(65536)

    def cmd(self, line):
        with self.lock:
            self.s.sendall((line + "\n").encode())
            time.sleep(0.05)
            try:
                self.s.recv(65536)
            except socket.timeout:
                pass

    def type(self, text, delay=0.09):
        for ch in text:
            key = KEYS.get(ch, ch)
            if ch.isupper():
                key = "shift-" + ch.lower()
            self.cmd(f"sendkey {key}")
            time.sleep(delay)
        self.cmd("sendkey ret")


def font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def wrap(draw, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def compose(ppm, caption, out):
    img = Image.open(ppm).convert("RGB").resize((W, H - CAPTION_H), Image.NEAREST)
    frame = Image.new("RGB", (W, H), (18, 18, 22))
    frame.paste(img, (0, 0))
    d = ImageDraw.Draw(frame)
    f = font(28)
    y = H - CAPTION_H + 18
    for line in wrap(d, caption, f, W - 60)[:3]:
        d.text((30, y), line, fill=(240, 240, 240), font=f)
        y += 36
    frame.save(out)


def end_card(out):
    frame = Image.new("RGB", (W, H), (18, 18, 22))
    d = ImageDraw.Draw(frame)
    y = 250
    for i, line in enumerate(END_CARD):
        f = font(48 if i == 0 else 28)
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, fill=(240, 240, 240), font=f)
        y += 90 if i == 0 else 50
    frame.save(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "aetheros-demo.mp4"))
    ap.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    a = ap.parse_args()
    # QEMU's monitor can't take a path containing spaces, so frames go to the
    # system temp directory.
    work = os.path.join(tempfile.gettempdir(), "aetheros_demo_frames")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    img = os.path.join(work, "data.img")
    ab.build_data_image(img, {"demo.axe": open(os.path.join(HERE, "demo.axe"), encoding="utf-8").read()})
    qemu = subprocess.Popen([ab.DEFAULT_QEMU, "-drive", f"format=raw,file={BIN}",
                             "-drive", f"file={img},format=raw,if=ide,index=1",
                             "-monitor", f"tcp:127.0.0.1:{PORT},server,nowait",
                             "-display", "none", "-serial", "null"])
    mon = Monitor(PORT)
    frames, caption, stop = [], [SCRIPT[0][0]], threading.Event()

    def shoot():
        n = 0
        while not stop.is_set():
            p = os.path.join(work, f"raw{n:05d}.ppm")
            mon.cmd(f"screendump {p}")
            frames.append((p, caption[0]))
            n += 1
            time.sleep(1 / FPS)

    t = threading.Thread(target=shoot)
    t.start()
    try:
        for text, command, hold in SCRIPT:
            caption[0] = text
            if command:
                time.sleep(0.8)
                mon.type(command)
            time.sleep(hold)
    finally:
        stop.set()
        t.join()
        mon.cmd("quit")
        qemu.wait(timeout=20)

    time.sleep(0.5)
    k = 0
    for p, cap in frames:
        if os.path.exists(p) and os.path.getsize(p) > 0:
            compose(p, cap, os.path.join(work, f"f{k:05d}.png"))
            k += 1
    end_card(os.path.join(work, "end.png"))
    for _ in range(FPS * 6):
        shutil.copy(os.path.join(work, "end.png"), os.path.join(work, f"f{k:05d}.png"))
        k += 1
    subprocess.run([a.ffmpeg, "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", os.path.join(work, "f%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-r", "30", a.out], check=True)
    for p in glob.glob(os.path.join(work, "raw*.ppm")):
        os.remove(p)
    print(f"{k} frames, {k / FPS:.0f} s -> {a.out}")


if __name__ == "__main__":
    main()
