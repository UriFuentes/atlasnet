"""Original background loop for ATLAS ("Night Watch"), synthesised from scratch with numpy.

No samples and no outside material: every sound below is generated here.
D minor, 88 BPM, 32 bars (about 87 s). Everything is written into a circular buffer and
filtered/reverberated with circular FFTs, so tails wrap round and the loop has no seam.

    python pipelines/audio/compose.py <out.wav>
    ffmpeg -y -i <out.wav> -c:a libmp3lame -b:a 128k site/audio/night-watch.mp3

The file holds GUARD seconds of the loop's end before it and of its start after it. The page loops
from GUARD to GUARD + 87.0748 s, so the silence an mp3 encoder adds at both ends is never heard.
"""
import sys
import wave

import numpy as np

SR = 44100
STEP = 7500                 # samples per 16th note (88.2 BPM; small factors keep the FFTs fast)
BAR = STEP * 16
BARS = 32
N = BAR * BARS
GUARD = SR // 10            # 0.1 s of wrapped audio on each side (MUS.PRE in site/index.html)
rng = np.random.default_rng(88)

FREQS = np.fft.rfftfreq(N, 1 / SR)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def bus():
    return np.zeros((2, N))


def add(b, start, sig, gain=1.0, pan=0.0):
    """Mix a mono signal into a stereo bus at a sample position, wrapping past the end."""
    idx = (int(start) + np.arange(len(sig))) % N
    a = (pan + 1) * np.pi / 4
    b[0, idx] += sig * gain * np.cos(a) * 1.414
    b[1, idx] += sig * gain * np.sin(a) * 1.414


def filt(b, lo=None, hi=None, order=2):
    """Zero-phase Butterworth-shaped band limits, applied circularly."""
    h = np.ones_like(FREQS)
    if hi:
        h /= np.sqrt(1 + (FREQS / hi) ** (2 * order))
    if lo:
        h *= 1 / np.sqrt(1 + (lo / np.maximum(FREQS, 1e-3)) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(b, axis=-1) * h, N, axis=-1)


def reverb(b, secs=3.2, hi=4200, lo=160, pre=0.025):
    n = int(secs * 1.6 * SR)
    t = np.arange(n) / SR
    ir = np.zeros((2, N))
    p = int(pre * SR)
    ir[:, p:p + n] = rng.standard_normal((2, n)) * np.exp(-6.9 * t / secs) * np.minimum(1, t / 0.012)
    ir = filt(ir, lo, hi, 1)
    ir /= np.sqrt((ir ** 2).sum(axis=1, keepdims=True))
    return np.fft.irfft(np.fft.rfft(b, axis=-1) * np.fft.rfft(ir, axis=-1), N, axis=-1)


def echo(b, steps, fb=0.45, n=6, spread=True):
    out = np.zeros_like(b)
    for k in range(1, n + 1):
        s = np.roll(b, k * steps * STEP, axis=-1) * fb ** k
        out += s[::-1] if spread and k % 2 else s
    return out


def level(points):
    """Smooth automation over the loop from (bar, value) points; wraps from the last bar to the first."""
    x = np.arange(N) / BAR
    xs = [p[0] for p in points] + [BARS]
    ys = [p[1] for p in points] + [points[0][1]]
    return np.interp(x, xs, ys)


# ---- harmony: two bars per chord, eight-bar cycle -------------------------------------------------
ROOT = [38, 38, 34, 34, 31, 31, 33, 33]
PAD = [(50, 57, 64, 65), (46, 57, 62, 65), (43, 58, 62, 69), None]
PAD_A = [(45, 57, 62, 64), (45, 58, 61, 64)]           # Asus4, then A with a flat ninth


# ---- instruments ----------------------------------------------------------------------------------
def pulse_note(f, dur, bright):
    t = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(t)
    for k in range(1, 15):
        if k * f > 5000:
            break
        s += np.sin(2 * np.pi * k * f * t) / k * np.exp(-t * (2.5 + k * (5.5 - 4 * bright)))
    env = np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.03)
    return np.tanh(1.3 * s * env)


def pad_note(f, dur):
    t = np.arange(int(dur * SR)) / SR
    out = []
    for side in range(2):
        s = np.zeros_like(t)
        for cents in (-9, -3, 4, 10):
            ff = f * 2 ** ((cents + (2 if side else -2)) / 1200)
            for k in range(1, 9):
                s += np.sin(2 * np.pi * k * ff * t + rng.uniform(0, 6.28)) / k ** 1.5
        out.append(s)
    env = np.sin(np.clip(t / 1.6, 0, 1) * np.pi / 2) ** 2 * np.sin(np.clip((dur - t) / 1.9, 0, 1) * np.pi / 2) ** 2
    return np.array(out) * env


def bell(f, dur=3.5):
    t = np.arange(int(dur * SR)) / SR
    mod = np.sin(2 * np.pi * f * 3.01 * t) * 1.1 * np.exp(-t * 5)
    s = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 1.7) + 0.35 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 3.2)
    return s * np.minimum(1, t / 0.006) * np.minimum(1, (dur - t) / 0.1)


def pluck(f):
    t = np.arange(int(0.32 * SR)) / SR
    s = sum(np.sin(2 * np.pi * k * f * t) / k * np.exp(-t * (9 + 6 * k)) for k in (1, 2, 3, 4, 5))
    return s * np.minimum(1, t / 0.003) * np.minimum(1, (0.32 - t) / 0.03)


def drum(f0=88, f1=43, dur=1.1):
    t = np.arange(int(dur * SR)) / SR
    phase = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 26)) / SR
    skin = rng.standard_normal(len(t))
    skin = np.convolve(skin, np.ones(24) / 24, 'same') * np.exp(-t * 45) * 1.6
    return (np.sin(phase) * np.exp(-t * 4.6) + skin) * np.minimum(1, t / 0.002) * np.minimum(1, (dur - t) / 0.05)


def tick(decay):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    s = np.diff(rng.standard_normal(n + 1))
    return s * np.exp(-t * decay) * np.minimum(1, t / 0.006)


# ---- arrangement: 0 watch / 8 build / 16 briefing / 24 stand-down ----------------------------------
pulse, pad, arp, lead, drums, ticks, air, low = (bus() for _ in range(8))

for bar in range(BARS):
    sec, cyc = bar // 8, bar % 8
    at = bar * BAR
    root = ROOT[cyc]
    chord = PAD_A[cyc - 6] if cyc >= 6 else PAD[cyc // 2]
    bright = 0.5 - 0.5 * np.cos(2 * np.pi * bar / BARS)          # opens towards the middle of the loop

    for s in range(0, 16, 2):                                    # eighth-note pulse, accents 3+3+2
        acc = 1.0 if s in (0, 6, 12) else 0.55
        note = root + (12 if s == 14 and cyc % 2 else 0)
        add(pulse, at + s * STEP, pulse_note(hz(note), 0.30, bright * 0.8 + 0.2 * acc), acc)

    if cyc < 6 and cyc % 2 == 0 or cyc >= 6:                     # pad, overlapping into the next chord
        dur = (2 if cyc < 6 else 1) * BAR / SR + 1.5
        for i, m in enumerate(chord):
            st = pad_note(hz(m), dur)
            idx = (at + np.arange(st.shape[1])) % N
            pad[:, idx] += st * (0.8 if i == 0 else 0.55)

    if sec in (1, 2) or (sec == 3 and cyc < 4):                  # muted sixteenth figure
        tones = [chord[1] + 12, chord[2] + 12, chord[3] + 12, chord[2] + 12]
        for s in range(16):
            if s % 8 in (0, 3, 5, 6):
                add(arp, at + s * STEP, pluck(hz(tones[(s + cyc) % 4])), 0.9 if s % 8 == 0 else 0.6,
                    0.55 * np.sin(s * 1.3 + bar))

    if sec in (1, 2) or (sec == 3 and cyc < 4):                  # deep drum
        add(drums, at, drum(), 1.0)
        add(drums, at + 10 * STEP, drum(78, 46, 0.8), 0.5, 0.15)
        if cyc in (3, 7):
            for j, s in enumerate((13, 14, 15)):
                add(drums, at + s * STEP, drum(120, 70, 0.4), 0.22 + 0.08 * j, -0.3 + 0.3 * j)
    elif cyc % 4 == 0:
        add(drums, at, drum(70, 40, 1.4), 0.6)

    for s in range(16):                                          # clock ticks
        if s % 4 == 0 or (sec in (1, 2) and s % 2 == 0) or (sec == 2 and s in (7, 15)):
            add(ticks, at + s * STEP, tick(70 if s % 8 == 4 else 130), 1.0 if s % 8 == 4 else 0.5, 0.35 if s % 4 else -0.2)

    if sec == 2:                                                 # low bowed line under the briefing section
        for s, iv in ((0, 0), (6, 0), (12, 3 if cyc % 2 == 0 and cyc < 6 else 0)):
            f = hz(root + 12 + iv)
            n = int(0.62 * SR)
            t = np.arange(n) / SR
            v = sum(np.sin(2 * np.pi * k * f * (1 + d) * t) / k for k in range(1, 9) for d in (-0.003, 0.003))
            add(low, at + s * STEP, v * np.sin(np.pi * np.clip(t / 0.62, 0, 1)) ** 0.6, 0.5)

# bell line: (bar in cycle, 16th, note)
LINE = [(0, 6, 76), (0, 12, 74), (1, 8, 69), (2, 6, 77), (2, 12, 74), (3, 10, 70),
        (4, 6, 79), (4, 12, 77), (5, 8, 74), (6, 6, 76), (7, 2, 73), (7, 10, 70)]
for b, s, m in LINE:
    add(lead, (16 + b) * BAR + s * STEP, bell(hz(m)), 0.9, 0.12)
    if b < 4:
        add(lead, (24 + b) * BAR + s * STEP, bell(hz(m - 12)), 0.6, -0.15)
for b in (0, 4, 8, 12, 28):                                      # lone sonar ping in the quieter parts
    add(lead, b * BAR + 4 * STEP, bell(hz(81), 4), 0.30, 0.4 if b % 8 else -0.4)

air += rng.standard_normal((2, N))                               # filtered room noise, swelling into each section
air = filt(air, 500, 1800, 2)
swell = sum(np.exp(-(((np.arange(N) / BAR - c + 16) % BARS - 16) / 1.1) ** 2) for c in (7.6, 15.6, 31.6))
air *= 0.25 + swell

# ---- mix ------------------------------------------------------------------------------------------
beat = (np.arange(N) % (4 * STEP)) / (4 * STEP)
duck = 1 - 0.22 * np.exp(-beat * 5) * level([(0, .3), (8, 1), (24, 1), (28, .3)])

pulse = filt(pulse, 38, 1500, 1) * level([(0, .75), (8, .9), (16, 1), (24, .95), (28, .75)])
pad = filt(pad, 110, 1500, 1) * duck * level([(0, .9), (16, 1), (24, 1.1), (28, 1)])
arp = filt(arp, 250, 3200, 1) * level([(0, 0), (8, .35), (12, .9), (16, 1), (24, .9), (28, 0)])
lead = filt(lead, 250, 4500, 1)
ticks = filt(ticks, 2500, 6000, 1)
low = filt(low, 70, 900, 1)
drums = filt(drums, 34, 2500, 1)


def norm(b, db):
    """Set a bus to an RMS level measured over the parts where it plays."""
    e = np.sqrt((b ** 2).mean(axis=0).reshape(BARS * 16, STEP).mean(axis=1))
    return b * 10 ** (db / 20) / np.sqrt((e[e > e.max() * 0.1] ** 2).mean())


pulse, pad, arp, lead = norm(pulse, -21), norm(pad, -23.5), norm(arp, -31), norm(lead, -27)
drums, ticks, air, low = norm(drums, -23), norm(ticks, -50), norm(air, -42), norm(low, -28)
arp += echo(arp, 3, 0.4, 4) * 0.6
lead += echo(lead, 6, 0.5, 5) * 0.6
wet = reverb(pad * 0.35 + arp * 0.5 + lead * 0.9 + drums * 0.22 + ticks * 0.4 + low * 0.4)
mix = pulse + pad + arp + lead + drums + ticks + air + low + wet * 0.75
mix = filt(mix, 30, 14000, 2)

mix = np.tanh(mix * 1.6) / 1.6
mix *= 10 ** (-2 / 20) / np.abs(mix).max()

with wave.open(sys.argv[1], 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.pad(mix, ((0, 0), (GUARD, GUARD)), mode='wrap').T * 32767).round().astype('<i2').tobytes())

seam = np.abs(mix[:, 0] - mix[:, -1]).max()
typical = np.abs(np.diff(mix, axis=1)).max()
print(f'{N / SR:.2f} s, seam step {seam:.4f} (largest step inside the track {typical:.4f})')
for name, b in dict(pulse=pulse, pad=pad, arp=arp, lead=lead, drums=drums, ticks=ticks, air=air, low=low, mix=mix).items():
    e = [20 * np.log10(np.sqrt((b[:, i * 4 * BAR:(i + 1) * 4 * BAR] ** 2).mean()) + 1e-6) for i in range(8)]
    print(f'{name:6}', ' '.join(f'{x:6.1f}' for x in e))
