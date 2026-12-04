"""Render one scene module to an MP4, or to stills for checking.

A scene module defines:
    DURATION = 8.0                      # seconds (7-10)
    def draw(t: float) -> PIL.Image      # full 1080x1920 RGB frame at time t

Usage:
    python render_scene.py scenes/scene1.py out/scene1.mp4
    python render_scene.py scenes/scene1.py out/stills --stills 0.5,3,6.5
"""
import argparse, importlib.util, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlib  # noqa: E402


def load(path):
    spec = importlib.util.spec_from_file_location("scene", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("out")
    ap.add_argument("--stills", help="comma-separated times; writes PNGs to OUT dir")
    a = ap.parse_args()
    m = load(a.scene)
    dur = float(m.DURATION)
    if a.stills:
        os.makedirs(a.out, exist_ok=True)
        base = os.path.splitext(os.path.basename(a.scene))[0]
        for s in a.stills.split(","):
            t = float(s)
            p = os.path.join(a.out, f"{base}_t{t:05.2f}.png")
            m.draw(t).save(p)
            print(p)
        return
    n = int(round(dur * vlib.FPS))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{vlib.W}x{vlib.H}", "-r", str(vlib.FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-r", str(vlib.FPS), a.out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        img = m.draw(i / vlib.FPS)
        if img.size != (vlib.W, vlib.H):
            img = img.resize((vlib.W, vlib.H))
        pr.stdin.write(img.convert("RGB").tobytes())
    pr.stdin.close()
    if pr.wait() != 0:
        sys.exit("ffmpeg failed")
    print(a.out)


if __name__ == "__main__":
    main()
