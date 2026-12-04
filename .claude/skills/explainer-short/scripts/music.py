"""Quiet background music, standard library only (wave, math, struct).

Slow loop of 4 chords in soft sine/triangle tones, a light pulse on the beat,
1 s fade in, 2 s fade out, peaks at 25% of full scale.

Usage: python music.py OUT.wav SECONDS [--bpm 80] [--mood calm|bright]
"""
import argparse, math, struct, wave

SR = 44100


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


PROGS = {
    # I - V - vi - IV in C, voiced low and soft
    "bright": [[48, 55, 60, 64], [43, 55, 59, 62], [45, 57, 60, 64], [41, 53, 57, 60]],
    # vi - IV - I - V, a little more reflective
    "calm": [[45, 52, 57, 60], [41, 53, 57, 60], [48, 55, 60, 64], [43, 50, 55, 59]],
}


def tri(ph):
    x = (ph / (2 * math.pi)) % 1.0
    return 4 * abs(x - 0.5) - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("seconds", type=float)
    ap.add_argument("--bpm", type=float, default=80)
    ap.add_argument("--mood", default="bright", choices=list(PROGS))
    a = ap.parse_args()
    bpm = max(70, min(90, a.bpm))
    beat = 60.0 / bpm
    bar = beat * 4
    chords = PROGS[a.mood]
    n = int(a.seconds * SR)
    buf = [0.0] * n
    for i in range(n):
        t = i / SR
        ci = int(t / bar) % 4
        tb = t % bar
        # soft chord-change swell
        env = min(1.0, tb / 0.25) * (0.75 + 0.25 * math.cos(2 * math.pi * tb / bar))
        s = 0.0
        for k, note in enumerate(chords[ci]):
            f = midi(note)
            w = 2 * math.pi * f * t
            s += (0.6 * math.sin(w) + 0.25 * tri(w)) * (0.9 if k == 0 else 0.55)
        s *= env * 0.25
        # light pulse on the beat: soft low thump
        tp = t % beat
        s += 0.35 * math.sin(2 * math.pi * 70 * tp) * math.exp(-tp * 18)
        # high plucked note on beats 2 and 4 (arpeggio from chord)
        bi = int(tb / beat)
        if bi % 2 == 1:
            f = midi(chords[ci][(bi // 2 + 2) % 4] + 12)
            s += 0.12 * math.sin(2 * math.pi * f * tp) * math.exp(-tp * 4)
        buf[i] = s
    peak = max(abs(x) for x in buf) or 1.0
    scale = 0.25 / peak
    fin, fout = 1.0 * SR, 2.0 * SR
    with wave.open(a.out, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        frames = bytearray()
        for i, x in enumerate(buf):
            g = min(1.0, i / fin, (n - i) / fout)
            v = int(max(-1, min(1, x * scale * g)) * 32767)
            frames += struct.pack("<hh", v, v)
        wf.writeframes(bytes(frames))
    print(a.out, f"{n / SR:.2f}s")


if __name__ == "__main__":
    main()
