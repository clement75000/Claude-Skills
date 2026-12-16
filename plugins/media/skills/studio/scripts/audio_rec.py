"""Records what an output device plays (WASAPI loopback) to a WAV until 'q' arrives on stdin.

    <venv python> -I audio_rec.py <out.wav> <device name part, e.g. "Speakers">
    <venv python> -I audio_rec.py --list

Venv (once): python -m venv out/media/.venv && out/media/.venv/Scripts/python -m pip install pyaudiowpatch edge-tts

Prints "audio-start <epoch ms>" with the first captured block (to line the sound up with the
video) and "audio-stats overflows=<n> padded_s=<s>" at the end.

Callback mode: PortAudio's own thread queues each block and a writer thread saves it, and the
process runs above normal priority (it needs ~1 % CPU, on time). A blocking read in a Python loop
loses sound whenever MSFS takes every core (external views, takeoff roll). Loopback delivers
nothing while the device is silent, so silence over 200 ms is padded to keep real time.
"""
import ctypes
import queue
import sys
import threading
import time
import wave

import pyaudiowpatch as pa

audio = pa.PyAudio()
if sys.argv[1:] == ["--list"]:
    for d in audio.get_loopback_device_info_generator():
        print(d["name"])
    sys.exit(0)
if len(sys.argv) != 3:
    sys.exit(__doc__)
out_path, hint = sys.argv[1], sys.argv[2]

try:  # ABOVE_NORMAL_PRIORITY_CLASS
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x8000)
except Exception:
    pass

dev = next((d for d in audio.get_loopback_device_info_generator() if hint.lower() in d["name"].lower()), None)
if dev is None:
    sys.exit(f"no loopback device matching {hint!r} (try --list)")
rate, channels, frames = int(dev["defaultSampleRate"]), dev["maxInputChannels"], 1024
blocks = queue.Queue()
stop = threading.Event()
overflows = 0


def callback(data, count, info, status):
    global overflows
    if status & pa.paInputOverflow:
        overflows += 1
    blocks.put((time.time(), data))
    return (None, pa.paContinue)


wav = wave.open(out_path, "wb")
wav.setnchannels(channels)
wav.setsampwidth(2)
wav.setframerate(rate)
stream = audio.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                    input_device_index=dev["index"], frames_per_buffer=frames, stream_callback=callback)
threading.Thread(target=lambda: (sys.stdin.read(1), stop.set()), daemon=True).start()

start = None
written = 0  # frames
padded = 0
while not stop.is_set() or not blocks.empty():
    try:
        t, data = blocks.get(timeout=0.2)
    except queue.Empty:
        if start is not None and not stop.is_set():
            # The device plays nothing: pad with silence up to real time.
            behind = int((time.time() - start) * rate) - written
            if behind > rate // 5:
                wav.writeframes(b"\0" * behind * channels * 2)
                written += behind
                padded += behind
        continue
    if start is None:
        start = t - frames / rate
        print(f"audio-start {int(start * 1000)}", flush=True)
    wav.writeframes(data)
    written += len(data) // (channels * 2)

stream.stop_stream()
stream.close()
wav.close()
audio.terminate()
print(f"audio-stats overflows={overflows} padded_s={padded / rate:.1f}", flush=True)
