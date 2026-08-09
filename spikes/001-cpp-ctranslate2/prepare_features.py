from __future__ import annotations

import argparse
import struct
from pathlib import Path

import numpy as np
from faster_whisper.feature_extractor import FeatureExtractor


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("wav_npy", type=Path, help="mono float32 16 kHz .npy audio")
    parser.add_argument("output", type=Path, help="raw feature output")
    args = parser.parse_args()

    waveform = np.load(args.wav_npy).astype(np.float32, copy=False).reshape(-1)
    extractor = FeatureExtractor(
        feature_size=128,
        sampling_rate=16_000,
        hop_length=160,
        chunk_length=30,
        n_fft=400,
    )
    features = np.ascontiguousarray(extractor(waveform, padding=160), dtype=np.float32)
    with args.output.open("wb") as stream:
        stream.write(struct.pack("<II", features.shape[0], features.shape[1]))
        features.tofile(stream)
    print({"mel_bins": int(features.shape[0]), "frames": int(features.shape[1])})


if __name__ == "__main__":
    main()
