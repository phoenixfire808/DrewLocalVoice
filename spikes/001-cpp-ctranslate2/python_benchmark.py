from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from scipy.io import wavfile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--compute", default="int8_float16")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()

    rate, audio = wavfile.read(args.audio)
    if rate != 16_000:
        raise SystemExit(f"expected 16 kHz audio, got {rate}")
    waveform = np.asarray(audio, dtype=np.float32).reshape(-1)
    if np.issubdtype(audio.dtype, np.integer):
        waveform /= max(abs(np.iinfo(audio.dtype).min), np.iinfo(audio.dtype).max)

    load_start = time.perf_counter()
    model = WhisperModel(
        str(args.model),
        device="cuda",
        device_index=0,
        compute_type=args.compute,
        local_files_only=True,
    )
    load_seconds = time.perf_counter() - load_start

    def transcribe() -> str:
        segments, _info = model.transcribe(
            waveform,
            language="en",
            beam_size=1,
            best_of=1,
            vad_filter=False,
            condition_on_previous_text=False,
            temperature=0.0,
            without_timestamps=False,
            word_timestamps=True,
        )
        return " ".join(segment.text for segment in list(segments)).strip()

    first_start = time.perf_counter()
    text = transcribe()
    first_seconds = time.perf_counter() - first_start
    repeats = []
    for _ in range(max(1, args.runs)):
        start = time.perf_counter()
        text = transcribe() or text
        repeats.append(time.perf_counter() - start)
    print(json.dumps({
        "status": "ok",
        "language": "python",
        "compute_type": args.compute,
        "model_load_seconds": round(load_seconds, 4),
        "first_decode_seconds": round(first_seconds, 4),
        "repeat_decode_seconds": [round(value, 4) for value in repeats],
        "text": text,
    }))


if __name__ == "__main__":
    main()
