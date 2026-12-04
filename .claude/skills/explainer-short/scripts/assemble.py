"""Join scene MP4s, mix music under them, and write the deliverables.

Usage: python assemble.py OUTDIR scene1.mp4 scene2.mp4 ... [--music music.wav]
Writes OUTDIR/explainer.mp4, explainer-preview.gif (<2 MB), explainer-stills.png
"""
import argparse, json, os, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image  # noqa: E402


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stderr[-2000:]}")
    return r.stdout


def duration(p):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", p])
    return float(json.loads(out)["format"]["duration"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("scenes", nargs="+")
    ap.add_argument("--music")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    tmp = tempfile.mkdtemp()
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for s in a.scenes:
            f.write(f"file '{os.path.abspath(s)}'\n")
    joined = os.path.join(tmp, "joined.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
         "-c", "copy", joined])
    total = duration(joined)
    final = os.path.join(a.outdir, "explainer.mp4")
    silent = True
    if a.music and os.path.exists(a.music) and os.path.getsize(a.music) > 1000:
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", joined, "-i", a.music,
             "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
             "-af", f"apad,atrim=0:{total:.3f}", "-t", f"{total:.3f}",
             "-movflags", "+faststart", final])
        silent = False
    else:
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", joined, "-c", "copy",
             "-movflags", "+faststart", final])
    # GIF preview under 2 MB: shrink until it fits
    gif = os.path.join(a.outdir, "explainer-preview.gif")
    for width, fps in [(320, 10), (270, 8), (220, 8), (180, 6), (150, 5)]:
        pal = os.path.join(tmp, "pal.png")
        vf = f"fps={fps},scale={width}:-1:flags=lanczos"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", final, "-vf",
             f"{vf},palettegen=max_colors=64", pal])
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", final, "-i", pal, "-lavfi",
             f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", gif])
        if os.path.getsize(gif) < 2_000_000:
            break
    # Stills sheet: middle frame of each scene, in a row
    thumbs, t0 = [], 0.0
    for s in a.scenes:
        d = duration(s)
        p = os.path.join(tmp, f"still{len(thumbs)}.png")
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0 + d * 0.6:.2f}", "-i", final,
             "-frames:v", "1", "-vf", "scale=360:-1", p])
        thumbs.append(Image.open(p))
        t0 += d
    gap = 16
    tw, th = thumbs[0].size
    sheet = Image.new("RGB", (len(thumbs) * (tw + gap) + gap, th + 2 * gap), (0, 0, 0))
    for i, im in enumerate(thumbs):
        sheet.paste(im, (gap + i * (tw + gap), gap))
    sheet.save(os.path.join(a.outdir, "explainer-stills.png"))
    print(json.dumps({"video": final, "gif": gif, "gif_bytes": os.path.getsize(gif),
                      "stills": os.path.join(a.outdir, "explainer-stills.png"),
                      "seconds": round(total, 2), "silent": silent}))


if __name__ == "__main__":
    main()
