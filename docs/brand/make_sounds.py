"""
Erzeugt die mitgelieferten Töne (eigene Synthese, keine fremden Aufnahmen): pip install lameenc && python docs/brand/make_sounds.py

Je Ton und Anzahl Wiederholungen eine Datei: ein neu gestarteter Lautsprecher klänge abgehackt. Jede bleibt unter LIMIT, denn pyatv (AirPlay)
verklemmt sich, wenn eine Datei seinen Puffer von 64 KB fast füllt oder überschreitet (docs/LEARNINGS.md).
"""

import array
import math
from pathlib import Path

import lameenc

RATE = 22050
LIMIT = 50000
OUT = Path(__file__).resolve().parents[2] / "custom_components" / "vzug_panel" / "sounds"
# Name: (Länge in s, Noten als (Start, Frequenz, Abklingzeit), Obertöne als (Vielfaches, Anteil))
TONES = {
    "bell": (2.4, [(0, 880, 0.7), (0.5, 659.3, 0.9)], [(1, 1), (2.0, 0.35), (2.76, 0.25), (5.4, 0.08)]),
    "chime": (2.4, [(0, 523.3, 0.5), (0.22, 659.3, 0.5), (0.44, 784, 0.5), (0.66, 1046.5, 0.8)], [(1, 1), (2, 0.2), (3, 0.06)]),
    "marimba": (2.0, [(0, 392, 0.25), (0.16, 523.3, 0.25), (0.32, 659.3, 0.25), (0.6, 523.3, 0.25), (0.76, 784, 0.4)], [(1, 1), (3.9, 0.3), (9.2, 0.05)]),
    "pip": (1.2, [(0, 1318.5, 0.1), (0.2, 1318.5, 0.1), (0.4, 1568, 0.2)], [(1, 1), (2, 0.1)]),
}
OUT.mkdir(exist_ok=True)
for name, (length, notes, partials) in TONES.items():
    data = [0.0] * int(length * RATE)
    for start, freq, decay in notes:
        first = int(start * RATE)
        for i in range(first, len(data)):
            t = (i - first) / RATE
            data[i] += min(1, t / 0.004) * sum(a * math.exp(-t / decay * m**0.5) * math.sin(math.tau * freq * m * t) for m, a in partials)
    peak = max(map(abs, data))
    fade = int(0.06 * RATE)
    pcm = array.array("h", (int(v / peak * 26000 * min(1, (len(data) - i) / fade)) for i, v in enumerate(data)))
    for repeat in range(1, 6):
        for bits in (64, 56, 48, 40, 32):
            encoder = lameenc.Encoder()
            encoder.set_in_sample_rate(RATE)
            encoder.set_channels(1)
            encoder.set_bit_rate(bits)
            encoder.set_quality(2)
            encoder.silence()
            mp3 = bytes(encoder.encode(pcm.tobytes() * repeat) + encoder.flush())
            if len(mp3) < LIMIT:
                break
        (OUT / f"{name}-{repeat}.mp3").write_bytes(mp3)
