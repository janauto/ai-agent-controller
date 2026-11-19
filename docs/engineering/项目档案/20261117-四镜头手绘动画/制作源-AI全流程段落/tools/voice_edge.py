"""Narration master for this film with Microsoft Edge neural TTS (zh-CN-YunxiNeural), chosen by the user.

The Skill's built-in backends are local VoxCPM2 / VoiceStudio; an external voice enters as a finished master plus
character timestamps (continuous-narration.md, align.py --words). This tool follows the Skill's chunk rules:
one chunk per beat (every beat ends with a sentence mark), leading silence trimmed to 60 ms, the sentence end found
from the last word boundary, 0.12 s tail kept with a 50 ms cosine fade, joins of 0.40 s inside a page and 0.60 s at
a page change, 0.3 s after the last chunk. Word boundaries come from the TTS service itself (no ASR guessing).

The beat texts are sent to Microsoft's speech service (the user accepted this when choosing the voice).
"""
import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import edge_tts
import numpy as np

JOB = Path(__file__).resolve().parents[1]
VOICE, RATE = 'zh-CN-YunxiNeural', '+15%'
SR = 48000
OUT = JOB / 'inputs/narration'
CHUNKS = OUT / 'master-chunks'
REJOIN = '--rejoin' in sys.argv
JOIN = {'same_page': 0.40, 'page_change': 0.60, 'end': 0.30}


async def synth(text, mp3, rate=None):
    words = []
    com = edge_tts.Communicate(text, VOICE, rate=rate or RATE, boundary='WordBoundary')
    with open(mp3, 'wb') as f:
        async for chunk in com.stream():
            if chunk['type'] == 'audio':
                f.write(chunk['data'])
            elif chunk['type'] == 'WordBoundary':
                words.append({'text': chunk['text'], 'start': chunk['offset'] / 1e7, 'end': (chunk['offset'] + chunk['duration']) / 1e7})
    return words


def decode(mp3):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(mp3), '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, '<i2').astype(np.float64) / 32768


def db(x):
    return 20 * np.log10(np.maximum(np.sqrt(np.mean(x ** 2)) if len(x) else 0, 1e-9))


def trim(samples, words):
    frame = int(0.01 * SR)
    env = np.array([db(samples[i:i + frame]) for i in range(0, len(samples), frame)])
    voiced = np.flatnonzero(env > -40)
    head = max(0, voiced[0] * frame - int(0.06 * SR))
    # sentence end: from 0.12 s after the last word starts, the first 30 ms run below -40 dB
    last = words[-1]
    search = int(max(last['start'] + 0.12, last['end'] - 0.1) * SR)
    end = None
    run = int(0.03 * SR)
    for i in range(search, len(samples) - run, frame):
        if db(samples[i:i + run]) < -40:
            end = i
            break
    if end is None:
        raise ValueError('sentence end not found (truncated?)')
    tail = min(len(samples), end + int(0.12 * SR))
    out = samples[head:tail].copy()
    fade_in, fade_out = int(0.01 * SR), int(0.05 * SR)
    out[:fade_in] *= np.linspace(0, 1, fade_in)
    out[-fade_out:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, fade_out)))
    shift = head / SR
    return out, [{**w, 'start': round(max(0.0, w['start'] - shift), 3), 'end': round(max(0.01, w['end'] - shift), 3)} for w in words]


def write_wav(path, samples):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())


def main():
    CHUNKS.mkdir(parents=True, exist_ok=True)
    pages = json.loads((JOB / 'inputs/script.json').read_text())
    beats = [(p['id'], b) for p in pages for b in p['beats']]
    master, all_words, index = [], [], 0
    cursor = 0.0
    for k, (page, beat) in enumerate(beats):
        mp3 = CHUNKS / f'{k:03d}.mp3'
        if REJOIN:                                   # reuse the chunk already synthesised for this exact text
            old = json.loads((CHUNKS / f'{k:03d}.json').read_text())
            if old['text'] != beat['text'] or (old.get('rate') or RATE) != (beat.get('rate') or RATE):
                raise SystemExit(f'--rejoin: chunk {k:03d} is for different text/rate; synthesise again')
            with wave.open(str(CHUNKS / f'{k:03d}.wav')) as w:
                samples = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32768
            words = old['attempts'][0]['words']
        else:
            words = asyncio.run(synth(beat['text'], mp3, beat.get('rate')))
            if not words:
                raise SystemExit('no word boundaries for ' + beat['id'])
            samples, words = trim(decode(mp3), words)
            write_wav(CHUNKS / f'{k:03d}.wav', samples)
        peak = float(np.max(np.abs(samples)))
        speech_seconds = len(samples) / SR
        chars = sum(1 for c in beat['text'] if '一' <= c <= '鿿') + sum(1 for c in beat['text'] if c.isascii() and c.isalnum())
        record = {'text': beat['text'], 'units': [{'beat': beat['id'], 'text': beat['text']}], 'voice': VOICE, 'rate': beat.get('rate') or RATE,
                  'backend': 'edge-tts ' + edge_tts.__version__, 'seconds': round(speech_seconds, 3), 'peak': round(peak, 3),
                  'chars_per_second': round(chars / speech_seconds, 2),
                  'attempts': [{'status': 'PASS', 'words': words, 'timestamps': 'edge-tts WordBoundary'}]}
        (CHUNKS / f'{k:03d}.json').write_text(json.dumps(record, ensure_ascii=False, indent=1))
        master.append(samples)
        all_words += [{**w, 'start': round(w['start'] + cursor, 3), 'end': round(w['end'] + cursor, 3)} for w in words]
        cursor += len(samples) / SR
        nxt = beats[k + 1][0] if k + 1 < len(beats) else None
        gap = JOIN['end'] if nxt is None else JOIN['same_page' if nxt == page else 'page_change']
        gap = max(gap, float(beat.get('pause_after', 0)))   # a longer pause written on the beat (no new words)
        master.append(np.zeros(int(round(gap * SR))))
        cursor += round(gap * SR) / SR
        print(beat['id'], f'{speech_seconds:.2f}s', f'{record["chars_per_second"]} 字/秒', 'peak', round(peak, 2))
    full = np.concatenate(master)
    if np.max(np.abs(full)) > 0.98:
        raise SystemExit('clipping in master')
    write_wav(OUT / 'master.wav', full)
    (OUT / 'words.json').write_text(json.dumps({'words': all_words, 'source': 'edge-tts WordBoundary', 'voice': VOICE},
                                               ensure_ascii=False, indent=1))
    (OUT / 'master.voice.json').write_text(json.dumps({'identity': VOICE, 'backend': 'edge-tts ' + edge_tts.__version__,
                                                       'rate': RATE, 'join_pause_seconds': JOIN, 'chunks': len(beats),
                                                       'seconds': round(len(full) / SR, 3)}, ensure_ascii=False, indent=1))
    print('master', round(len(full) / SR, 2), 's')


if __name__ == '__main__':
    main()
