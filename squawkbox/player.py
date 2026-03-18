from __future__ import annotations

import logging
import threading
import time
from collections.abc import Generator

import miniaudio
import numpy as np
import torch

logger = logging.getLogger(__name__)


class Player:
    """Audio playback via miniaudio."""

    def play_buffer(self, audio: torch.Tensor, sample_rate: int = 24000) -> None:
        """Play a complete audio tensor. Blocks until playback finishes."""
        pcm = audio.numpy()
        duration = len(pcm) / sample_rate

        stream = miniaudio.stream_raw_pcm_memory(
            pcm.tobytes(),
            nchannels=1,
            sample_width=4,  # float32 = 4 bytes
            frames_to_read=1024,
        )

        with miniaudio.PlaybackDevice(
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
            sample_rate=sample_rate,
        ) as device:
            device.start(stream)
            time.sleep(duration + 0.1)

    def play_stream(
        self,
        chunk_generator: Generator[torch.Tensor],
        sample_rate: int = 24000,
    ) -> None:
        """Play audio chunks as they arrive from TTS. Blocks until done."""
        chunks: list[np.ndarray] = []
        lock = threading.Lock()
        generator_exhausted = False
        playback_done = threading.Event()
        total_samples = 0

        def feeder():
            nonlocal generator_exhausted, total_samples
            for chunk in chunk_generator:
                arr = chunk.numpy()
                with lock:
                    chunks.append(arr)
                    total_samples += len(arr)
            generator_exhausted = True

        feed_thread = threading.Thread(target=feeder, daemon=True)
        feed_thread.start()

        def audio_callback() -> Generator[bytes, int, None]:
            read_idx = 0
            buf = np.empty(0, dtype=np.float32)
            required_frames = yield b""

            while True:
                with lock:
                    while read_idx < len(chunks):
                        buf = np.concatenate([buf, chunks[read_idx]])
                        read_idx += 1

                if len(buf) >= required_frames:
                    out = buf[:required_frames]
                    buf = buf[required_frames:]
                    required_frames = yield out.tobytes()
                elif generator_exhausted and len(buf) > 0:
                    # Drain remaining with zero-padding to fill the frame
                    pad = np.zeros(required_frames - len(buf), dtype=np.float32)
                    out = np.concatenate([buf, pad])
                    buf = np.empty(0, dtype=np.float32)
                    yield out.tobytes()
                    playback_done.set()
                    return
                elif generator_exhausted:
                    playback_done.set()
                    return
                else:
                    # Yield silence while waiting for more chunks
                    silence = np.zeros(required_frames, dtype=np.float32)
                    required_frames = yield silence.tobytes()

        cb = audio_callback()
        next(cb)  # prime

        with miniaudio.PlaybackDevice(
            output_format=miniaudio.SampleFormat.FLOAT32,
            nchannels=1,
            sample_rate=sample_rate,
        ) as device:
            device.start(cb)
            playback_done.wait()
            # Small grace period for the final buffer to drain to hardware
            time.sleep(0.15)
