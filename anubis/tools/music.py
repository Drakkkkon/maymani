#!/usr/bin/env python3
"""Три мелодии в египетском духе, синтезированные кодом. Запуск: python3 tools/music.py (нужны numpy и ffmpeg)."""
import os, subprocess, tempfile, wave
import numpy as np
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'audio'))
SR = 32000
rng = np.random.default_rng(7)

def hz(semi, base=146.83):  # от ре малой октавы
    return base * 2 ** (semi / 12)
HIJAZ = [0, 1, 4, 5, 7, 8, 10]      # ре-фригийский доминантный («хиджаз»)
DOUBLE = [0, 1, 4, 5, 7, 8, 11]     # двойной гармонический
def deg(scale, d):
    return scale[d % 7] + 12 * (d // 7)

def env(n, a, r):
    e = np.ones(n); a = min(n, int(a * SR)); r = min(n, int(r * SR))
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.linspace(1, 0, r)
    return e
def pluck(f, dur, bright=0.5):     # уд, арфа: струна Карплуса — Стронга
    n = int(dur * SR); p = max(2, int(round(SR / f)))
    buf = rng.uniform(-1, 1, p)
    for _ in range(int((1 - bright) * 6)): buf = (buf + np.roll(buf, 1)) / 2
    buf -= buf.mean()
    out = np.empty(n + p); out[:p] = buf
    for i in range(p, n, p):
        prev = out[i - p:i]
        out[i:i + p] = 0.496 * (prev + np.roll(prev, 1))
    return out[:n] * env(n, 0.002, 0.08)
def ney(f, dur):                    # тростниковая флейта
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.007 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.25) * 3, 0, 1)
    bend = 1 - 0.035 * np.exp(-t * 18)
    ph = 2 * np.pi * np.cumsum(f * vib * bend) / SR
    tone = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)
    noise = np.convolve(rng.normal(0, 1, n), np.ones(6) / 6, 'same')
    return (tone + 0.22 * noise * (0.5 + 0.5 * np.sin(ph))) * env(n, 0.09, 0.18) * 0.6
def drone(f, dur):
    n = int(dur * SR); t = np.arange(n) / SR; s = 0
    for k, a in ((1, 1), (1.003, 0.8), (1.5, 0.35), (2.001, 0.3), (3, 0.08)):
        s = s + a * np.sin(2 * np.pi * f * k * t)
    return s * (0.8 + 0.2 * np.sin(2 * np.pi * 0.13 * t)) * env(n, 2, 2) * 0.35
def dum(v=1.0):                     # низкий удар дарбуки
    n = int(0.35 * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(75 + 70 * np.exp(-t * 35)) / SR
    return v * np.sin(ph) * np.exp(-t * 11) * env(n, 0.002, 0.05)
def tek(v=1.0):                     # щелчок по краю
    n = int(0.12 * SR); t = np.arange(n) / SR
    no = np.diff(rng.normal(0, 1, n + 1))
    return v * (0.35 * no + 0.5 * np.sin(2 * np.pi * 430 * t)) * np.exp(-t * 45) * env(n, 0.001, 0.02)
def riq(v=1.0):
    n = int(0.09 * SR); t = np.arange(n) / SR
    return v * np.diff(rng.normal(0, 1, n + 2), 2) * np.exp(-t * 55) * 0.16
def bell(f, dur=3.0):
    n = int(dur * SR); t = np.arange(n) / SR
    s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * d) for k, a, d in ((1, 1, 1.4), (2.76, .5, 2.6), (5.4, .2, 4)))
    return s * env(n, 0.003, 0.2) * 0.5

class Song:
    def __init__(s, bpm, bars):
        s.beat = 60 / bpm; s.len = int(bars * 4 * s.beat * SR); s.a = np.zeros(s.len)
    def add(s, beat, sig, v=1.0):
        """Хвост за концом переносится в начало — мелодия закольцована без шва."""
        i = int(beat * s.beat * SR) % s.len
        idx = (i + np.arange(len(sig))) % s.len
        np.add.at(s.a, idx, sig * v)
    def save(s, name, echo=0.25):
        a = s.a.copy()
        for delay, g in ((0.19, echo), (0.37, echo * 0.6), (0.61, echo * 0.35)):
            a += np.roll(s.a, int(delay * SR)) * g
        a = np.tanh(a / np.max(np.abs(a)) * 1.5); a *= min(0.15 / np.sqrt(np.mean(a * a)), 0.9 / np.max(np.abs(a)))
        with tempfile.NamedTemporaryFile(suffix='.wav') as f:
            with wave.open(f.name, 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((a * 32767).astype('<i2').tobytes())
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f.name, '-c:a', 'libvorbis', '-q:a', '3', name + '.ogg'], check=True)
        print(name, round(s.len / SR, 1), 'с')

# фразы: (ступень лада, длина в долях); сумма каждой — 8 долей (два такта)
A = [(7, 1.5), (8, .5), (9, 1), (8, 1), (7, 1), (6, .5), (5, .5), (4, 2)]
B = [(4, 1), (5, 1), (6, 1), (7, 1), (9, 1.5), (8, .5), (7, 2)]
C = [(9, 1), (10, .5), (11, .5), (10, 1), (9, 1), (8, 1.5), (9, .5), (7, 2)]
D = [(4, .5), (3, .5), (2, 1), (3, 1), (2, 1), (1, 1.5), (2, .5), (0, 2)]
def phrase(song, start, notes, fn, v, scale=HIJAZ, octave=0):
    b = start
    for d, ln in notes:
        fn(song, b, hz(deg(scale, d) + octave * 12), ln, v); b += ln
def flute(song, b, f, ln, v): song.add(b, ney(f, ln * song.beat + 0.12), v)
def oud(song, b, f, ln, v):
    song.add(b, pluck(f, ln * song.beat + 0.5, 0.65), v)
    k = 0.5
    while k < ln - 0.01:      # тремоло на длинных нотах
        song.add(b + k, pluck(f, 0.4, 0.55), v * 0.5); k += 0.5

# 1. Рассвет над Нилом — спокойная: арфа, флейта, мягкий барабан
s = Song(72, 24)
s.add(0, drone(hz(-12), 24 * 4 * s.beat + 2), 0.5)
for bar in range(24):
    root = [0, 0, 3, 0, 5, 4, 1, 0][bar % 8]
    for k, st in enumerate([0, 4, 7, 4, 9, 7, 4, 2]):
        s.add(bar * 4 + k * 0.5, pluck(hz(deg(HIJAZ, root + st)), 1.6, 0.35), 0.3 if k % 4 else 0.42)
    if bar >= 4:
        s.add(bar * 4, dum(), 0.4); s.add(bar * 4 + 2.5, tek(), 0.18)
for i, ph in enumerate([A, D, B, C, A]):
    phrase(s, 16 + i * 16, ph, flute, 0.5)
s.save('egypt1', 0.3)

# 2. Базар в Фивах — бодрая: уд, дарбука (ритм максум), бубен
s = Song(108, 32)
s.add(0, drone(hz(-12), 32 * 4 * s.beat + 2), 0.22)
for bar in range(32):
    o = bar * 4
    for at, kind in ((0, 'D'), (0.5, 'T'), (1.5, 'T'), (2, 'D'), (3, 'T')):
        s.add(o + at, dum() if kind == 'D' else tek(), 0.7 if kind == 'D' else 0.45)
    for at in (1, 2.5, 3.5, 3.75):
        s.add(o + at, tek(), 0.16)
    for k in range(8):
        s.add(o + k * 0.5, riq(), 1.0 if k % 2 else 0.55)
    root = [0, 0, 1, 0, 3, 3, 1, 0][bar % 8]
    s.add(o, pluck(hz(deg(HIJAZ, root) - 12), 1.0, 0.3), 0.55); s.add(o + 2, pluck(hz(deg(HIJAZ, root + 4) - 12), 1.0, 0.3), 0.4)
for i, ph in enumerate([A, A, B, D, C, C, B, D]):
    phrase(s, i * 16 if False else i * 8 * 2, ph, oud, 0.5)
    phrase(s, i * 16 + 8, [A, B, D][i % 3], oud if i < 4 else flute, 0.42)
s.save('egypt2', 0.18)

# 3. Тайна гробницы — тихая и тревожная: гул, колокольцы, редкий бубен
s = Song(60, 16)
s.add(0, drone(hz(-12), 16 * 4 * s.beat + 2), 0.9)
for bar in range(16):
    s.add(bar * 4, dum(), 0.5)
    if bar % 2: s.add(bar * 4 + 2.5, dum(), 0.28); s.add(bar * 4 + 3, tek(), 0.1)
for i, ph in enumerate([D, A, D, C]):
    phrase(s, i * 16 + 4, ph, flute, 0.42, DOUBLE, 0)
for b, d in ((0, 7), (11, 11), (14, 8), (27, 14), (30, 9), (43, 11), (46, 7), (59, 13), (62, 7)):
    s.add(b, bell(hz(deg(DOUBLE, d) + 12)), 0.22)
s.save('egypt3', 0.4)
