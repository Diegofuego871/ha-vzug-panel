"""Erzeugt die mitgelieferten Töne (eigene Synthese, keine fremden Aufnahmen): python docs/brand/make_sounds.py"""

import array
import math
from pathlib import Path
import wave

RATE = 22050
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
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(pcm.tobytes())
