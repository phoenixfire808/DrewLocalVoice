from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

SAMPLE_RATE = 16_000


def tail_is_quiet(
    samples: np.ndarray,
    processed_samples: int,
    max_tail_seconds: float = 0.3,
    rms_threshold: float = 0.003,
    sample_rate: int = SAMPLE_RATE,
) -> bool:
    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    processed = max(0, min(int(processed_samples), int(audio.size)))
    tail = audio[processed:]
    if tail.size > int(max_tail_seconds * sample_rate):
        return False
    if not tail.size:
        return True
    rms = float(np.sqrt(np.mean(np.square(tail, dtype=np.float32))))
    return rms <= rms_threshold


@dataclass(frozen=True)
class TimedWord:
    word: str
    start: float
    end: float
    probability: float = 0.0


class TimestampCommitter:
    """Expose only old, repeated, timestamp-consistent words for live insertion."""

    def __init__(
        self,
        *,
        stability_lag_seconds: float = 1.0,
        holdback_words: int = 4,
        timestamp_tolerance_seconds: float = 0.45,
    ):
        self.stability_lag_seconds = max(0.0, float(stability_lag_seconds))
        self.holdback_words = max(0, int(holdback_words))
        self.timestamp_tolerance_seconds = max(
            0.0, float(timestamp_tolerance_seconds)
        )
        self._previous: tuple[TimedWord, ...] = ()
        self._committed_end = -1.0
        self._committed_text = ""

    @staticmethod
    def _token(word: TimedWord) -> str:
        return re.sub(r"\s+", "", word.word).casefold()

    def _same_word(self, left: TimedWord, right: TimedWord) -> bool:
        return bool(
            self._token(left) == self._token(right)
            and abs(left.start - right.start) <= self.timestamp_tolerance_seconds
            and abs(left.end - right.end) <= self.timestamp_tolerance_seconds
        )

    def reset(self) -> None:
        self._previous = ()
        self._committed_end = -1.0
        self._committed_text = ""

    def update(
        self, words: tuple[TimedWord, ...], *, audio_seconds: float
    ) -> str:
        current = tuple(
            word
            for word in words
            if word.word.strip() and word.end > self._committed_end + 0.02
        )
        stable_count = 0
        for previous, latest in zip(self._previous, current):
            if not self._same_word(previous, latest):
                break
            stable_count += 1

        cutoff = float(audio_seconds) - self.stability_lag_seconds
        time_eligible = 0
        for word in current:
            if word.end > cutoff:
                break
            time_eligible += 1
        tail_eligible = max(0, len(current) - self.holdback_words)
        commit_count = min(stable_count, time_eligible, tail_eligible)
        if commit_count:
            committed_words = current[:commit_count]
            piece = "".join(word.word for word in committed_words)
            if (
                self._committed_text
                and piece
                and not piece[0].isspace()
                and piece[0] not in ",.;:!?%)]}"
            ):
                piece = " " + piece
            self._committed_text = (self._committed_text + piece).strip()
            self._committed_end = committed_words[-1].end
            current = current[commit_count:]

        self._previous = current
        return self._committed_text


@dataclass(frozen=True)
class StreamResult:
    text: str
    processed_samples: int
    inference_seconds: float
    completed_at: float
    reused_partial: bool = False
    stop_to_text_seconds: float = 0.0
    windowed: bool = False
    words: tuple[TimedWord, ...] = ()
    stable_text: str = ""


class StreamingDictation:
    """Single-flight rolling transcription with guarded cached finalization."""

    def __init__(
        self,
        backend,
        profile,
        *,
        on_partial: Optional[Callable[[StreamResult], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
        interval_seconds: float = 0.7,
        min_audio_seconds: float = 1.0,
        min_new_audio_seconds: float = 0.45,
        max_quiet_tail_seconds: float = 0.05,
        quiet_rms_threshold: float = 0.003,
        allow_quiet_tail_reuse: bool = False,
        max_partial_audio_seconds: float = 30.0,
        timestamp_stability_lag_seconds: float = 1.0,
        timestamp_holdback_words: int = 4,
        timestamp_tolerance_seconds: float = 0.45,
        final_decoding_mode: str = "fast_full_buffer",
        final_worker_wait_seconds: float = 3.0,
        sample_rate: int = SAMPLE_RATE,
    ):
        self.backend = backend
        self.profile = profile
        self.on_partial = on_partial
        self.on_error = on_error
        self.interval_seconds = interval_seconds
        self.min_audio_samples = int(min_audio_seconds * sample_rate)
        self.min_new_samples = int(min_new_audio_seconds * sample_rate)
        self.max_quiet_tail_seconds = max_quiet_tail_seconds
        self.quiet_rms_threshold = quiet_rms_threshold
        self.allow_quiet_tail_reuse = bool(allow_quiet_tail_reuse)
        self.final_decoding_mode = str(final_decoding_mode)
        self.final_worker_wait_seconds = max(0.1, float(final_worker_wait_seconds))
        self.sample_rate = sample_rate
        self.max_partial_samples = max(
            self.min_audio_samples,
            int(max_partial_audio_seconds * sample_rate),
        )
        self._inference_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._cancel_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._recorder = None
        self._latest: Optional[StreamResult] = None
        self._timestamp_committer = TimestampCommitter(
            stability_lag_seconds=timestamp_stability_lag_seconds,
            holdback_words=timestamp_holdback_words,
            timestamp_tolerance_seconds=timestamp_tolerance_seconds,
        )

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    @property
    def latest(self) -> Optional[StreamResult]:
        with self._state_lock:
            return self._latest

    def _transcribe(
        self,
        audio: np.ndarray,
        reused_partial: bool = False,
        *,
        fast: bool = True,
        processed_samples: Optional[int] = None,
        windowed: bool = False,
        window_start_samples: int = 0,
    ) -> StreamResult:
        text, metrics = self.backend.transcribe_samples(audio, self.profile, fast=fast)
        offset_seconds = max(0, int(window_start_samples)) / self.sample_rate
        words = tuple(
            TimedWord(
                word=str(item.get("word", "")),
                start=float(item.get("start", 0.0)) + offset_seconds,
                end=float(item.get("end", 0.0)) + offset_seconds,
                probability=float(item.get("probability", 0.0)),
            )
            for item in (metrics.get("words", ()) or ())
            if str(item.get("word", "")).strip()
        )
        total_samples = int(
            audio.size if processed_samples is None else processed_samples
        )
        stable_text = self._timestamp_committer.update(
            words,
            audio_seconds=total_samples / self.sample_rate,
        )
        return StreamResult(
            text=text,
            processed_samples=total_samples,
            inference_seconds=float(metrics.get("transcribe_seconds", 0.0)),
            completed_at=time.monotonic(),
            reused_partial=reused_partial,
            windowed=windowed,
            words=words,
            stable_text=stable_text,
        )

    def process_snapshot(self, samples: np.ndarray) -> Optional[StreamResult]:
        audio = np.ascontiguousarray(
            np.asarray(samples, dtype=np.float32).reshape(-1)
        )
        if audio.size < self.min_audio_samples:
            return None
        with self._inference_lock:
            latest = self.latest
            if latest and audio.size - latest.processed_samples < self.min_new_samples:
                return latest
            processed_samples = int(audio.size)
            windowed = processed_samples > self.max_partial_samples
            inference_audio = (
                audio[-self.max_partial_samples :] if windowed else audio
            )
            result = self._transcribe(
                inference_audio,
                processed_samples=processed_samples,
                windowed=windowed,
                window_start_samples=processed_samples - int(inference_audio.size),
            )
            with self._state_lock:
                self._latest = result
            if self.on_partial and result.text:
                self.on_partial(result)
            return result

    def start(self, recorder) -> None:
        if not self.cancel():
            raise RuntimeError("Previous streaming worker is still stopping")
        self._recorder = recorder
        with self._state_lock:
            self._latest = None
        self._timestamp_committer.reset()
        self._cancel_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            daemon=False,
            name="instant-streaming-stt",
        )
        self._thread.start()

    def _run(self) -> None:
        while not self._cancel_event.wait(self.interval_seconds):
            recorder = self._recorder
            if recorder is None:
                return
            try:
                self.process_snapshot(recorder.snapshot())
            except Exception as exc:
                if self.on_error:
                    self.on_error(exc)
                # Finalization still gets one explicit pass and surfaces its error.
                return

    def cancel(self, timeout: float = 3.0) -> bool:
        self._cancel_event.set()
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=timeout)
        self._recorder = None
        if thread and thread.is_alive():
            return False
        self._thread = None
        return True

    def finalize(self, samples: np.ndarray) -> StreamResult:
        stop_started = time.monotonic()
        self.cancel(timeout=self.final_worker_wait_seconds)
        audio = np.ascontiguousarray(
            np.asarray(samples, dtype=np.float32).reshape(-1)
        )
        latest = self.latest
        if self.allow_quiet_tail_reuse and latest and not latest.windowed and latest.text and tail_is_quiet(
            audio,
            latest.processed_samples,
            max_tail_seconds=self.max_quiet_tail_seconds,
            rms_threshold=self.quiet_rms_threshold,
            sample_rate=self.sample_rate,
        ):
            return StreamResult(
                text=latest.text,
                processed_samples=int(audio.size),
                inference_seconds=latest.inference_seconds,
                completed_at=time.monotonic(),
                reused_partial=True,
                stop_to_text_seconds=time.monotonic() - stop_started,
            )
        with self._inference_lock:
            result = self._transcribe(
                audio,
                fast=self.final_decoding_mode != "accurate_full_buffer",
            )
        return StreamResult(
            text=result.text,
            processed_samples=result.processed_samples,
            inference_seconds=result.inference_seconds,
            completed_at=result.completed_at,
            reused_partial=False,
            stop_to_text_seconds=time.monotonic() - stop_started,
        )
