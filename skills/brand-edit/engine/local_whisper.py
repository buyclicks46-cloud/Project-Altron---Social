"""Local, no-API-key stand-in for the OpenAI client used by roughcut.py.

Mimics only `client.audio.transcriptions.create(...)` as roughcut.py calls it.
Env: PRODUCE_WHISPER_MODEL (default small), PRODUCE_WHISPER_DEVICE (cpu|cuda, default cpu).
"""
import os
from types import SimpleNamespace

from faster_whisper import WhisperModel


class _Transcriptions:
    def __init__(self):
        device = os.environ.get("PRODUCE_WHISPER_DEVICE", "cpu")
        self.model = WhisperModel(os.environ.get("PRODUCE_WHISPER_MODEL", "small"),
                                  device=device,
                                  compute_type="int8_float16" if device == "cuda" else "int8")

    def create(self, model=None, file=None, response_format="text",
               timestamp_granularities=None, language=None):
        words = "word" in (timestamp_granularities or [])
        segs, _ = self.model.transcribe(file.name, language=language, word_timestamps=words)
        segs = list(segs)
        if response_format == "text":
            return " ".join(s.text.strip() for s in segs)
        return SimpleNamespace(
            segments=[SimpleNamespace(text=s.text) for s in segs],
            words=[SimpleNamespace(word=w.word.strip(), start=w.start, end=w.end)
                   for s in segs for w in (s.words or [])])


class LocalClient:
    def __init__(self):
        self.audio = SimpleNamespace(transcriptions=_Transcriptions())
