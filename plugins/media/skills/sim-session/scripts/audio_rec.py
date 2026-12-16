"""Records what an output device plays (WASAPI loopback) to a WAV until 'q' arrives on stdin.

Usage: python audio_rec.py <out.wav> <device name substring>
Prints the epoch ms of the first captured block, for lining up with the video, and at the end one
"audio-stats" line: overflows (sound lost by the recorder) and seconds padded while the device was
silent.

Uses PyAudioWPatch: soundcard's loopback dropped about half the audio as exact-zero gaps
("data discontinuity in recording") and padded the file past real time, so the sound stuttered
and drifted behind the picture.

Capture runs in callback mode: PortAudio's own audio thread hands each block to a queue and a
writer thread saves it. The old blocking read in a Python loop, at the below-normal priority every
recorder inherits from run-step, missed its turn whenever MSFS took every core (climb, external
views): the WASAPI buffer overflowed, that sound was lost, and the wall-clock padding filled the
hole with silence (50-150 ms gaps, ~2.5 % of a 90 min flight). The process also raises itself to
above-normal priority: it needs ~1 % CPU, and must get it on time.
"""
import ctypes
import queue
import sys
import threading
import time
import wave

import pyaudiowpatch as pa

out_path, device_hint = sys.argv[1], sys.argv[2]
FRAMES = 1024
# Loopback delivers nothing while the device plays nothing (a parked, quiet sim). Only a silence
# this long is padded, so a late block (the recorder briefly delayed) is never mistaken for one.
IDLE_S = 0.2

try:
    ABOVE_NORMAL_PRIORITY_CLASS = 0x8000
    k32 = ctypes.windll.kernel32
    k32.SetPriorityClass(k32.GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS)
except Exception:  # best effort: not Windows, or not allowed
    pass

p = pa.PyAudio()
dev = next(
    d for d in p.get_loopback_device_info_generator() if device_hint.lower() in d["name"].lower()
)
rate, channels = int(dev["defaultSampleRate"]), int(dev["maxInputChannels"])
stop = threading.Event()
threading.Thread(target=lambda: (sys.stdin.read(1), stop.set()), daemon=True).start()

blocks = queue.Queue()
overflows = 0


def on_block(data, frame_count, _time_info, status):
    global overflows
    if status & pa.paInputOverflow:
        overflows += 1
    blocks.put((time.time(), data, frame_count))
    return (None, pa.paContinue)


stream = p.open(
    format=pa.paInt16,
    channels=channels,
    rate=rate,
    input=True,
    input_device_index=dev["index"],
    frames_per_buffer=FRAMES,
    stream_callback=on_block,
)
padded = 0
with wave.open(out_path, "wb") as wav:
    wav.setnchannels(channels)
    wav.setsampwidth(2)
    wav.setframerate(rate)
    start = None
    written = 0
    stream.start_stream()
    while not stop.is_set():
        try:
            at, data, n = blocks.get(timeout=0.05)
        except queue.Empty:
            if start is None:
                continue
            # Nothing came: the device is silent. Pad up to the wall clock once that lasts IDLE_S,
            # so the file stays as long as the take and in sync with the video.
            gap = int((time.time() - start) * rate) - written
            if gap > IDLE_S * rate:
                wav.writeframes(bytes(gap * channels * 2))
                written += gap
                padded += gap
            continue
        if start is None:
            start = at - n / rate
            print(f"audio-start {int(start * 1000)}", flush=True)
        wav.writeframes(data)
        written += n
    stream.stop_stream()
    while not blocks.empty():
        _, data, n = blocks.get_nowait()
        wav.writeframes(data)
        written += n
stream.close()
p.terminate()
print(f"audio-stats overflows={overflows} padded_s={padded / rate:.1f}", flush=True)
