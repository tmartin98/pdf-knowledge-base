import re
from collections import Counter
from collections.abc import Iterable
from functools import cache
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from piper import PiperVoice
from piper.download_voices import download_voice

VOICE_DIR = Path("data/voices")
# Measured on CPU with Hungarian questions: "small" ~1 s but mangles words and names, "large-v3-turbo" ~4 s
# and clearly better, especially with the document's names passed as hotwords.
WHISPER_MODEL = "large-v3-turbo"
MAX_HOTWORDS = 30
# shortcut: only Hungarian and English voices; other languages are read with the English voice. Add entries here for more.
VOICES = {"hu": "hu_HU-anna-medium", "en": "en_US-lessac-medium"}

WORD = re.compile(r"[^\W\d_][\w’'-]*")
SENTENCE_END = re.compile(r"[.!?…]+[\"”’)]*\s+")


@cache
def _whisper() -> WhisperModel:
    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")


@cache
def _voice(name: str) -> PiperVoice:
    path = VOICE_DIR / f"{name}.onnx"
    if not path.exists():
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        download_voice(name, VOICE_DIR)
    return PiperVoice.load(path)


def voice_for(language: str) -> str:
    return VOICES.get(language, VOICES["en"])


def find_names(texts: Iterable[str], limit: int = MAX_HOTWORDS) -> list[str]:
    """Likely proper names in the documents: capitalised words or word runs that are not sentence-initial,
    occur at least twice, and (for single words) are not mostly written in lowercase elsewhere."""
    names: Counter[str] = Counter()
    lowercase: Counter[str] = Counter()
    for text in texts:
        for sentence in SENTENCE_END.split(text):
            run: list[str] = []
            prev_end = 0
            for i, m in enumerate(WORD.finditer(sentence)):
                word = m.group()
                if word[0].islower():
                    lowercase[word] += 1
                capital = word[0].isupper() and i > 0
                if capital and run and sentence[prev_end : m.start()].isspace():
                    run.append(word)
                else:
                    if run:
                        names[" ".join(run)] += 1
                    run = [word] if capital else []
                prev_end = m.end()
            if run:
                names[" ".join(run)] += 1
    found = [
        n
        for n, c in names.most_common()
        # len > 2 drops "Mr"-style abbreviations; the regex drops "I’m", "I’ll".
        if c >= 2 and len(n) > 2 and not re.match(r"\w[’']", n) and (" " in n or lowercase[n.lower()] < c)
    ]
    return found[:limit]


def transcribe(audio_path: str, hotwords: list[str] | None = None) -> tuple[str, str]:
    """Speech to text. Returns the text and the detected language code (e.g. "hu").
    Hotwords (names from the documents) make Whisper more likely to spell them correctly."""
    segments, info = _whisper().transcribe(audio_path, hotwords=", ".join(hotwords or []) or None)
    return " ".join(s.text.strip() for s in segments).strip(), info.language


def speak(text: str, language: str) -> tuple[int, np.ndarray]:
    """Text to speech, in the format Gradio's Audio component accepts: (sample rate, int16 samples)."""
    voice = _voice(voice_for(language))
    chunks = list(voice.synthesize(text))
    return chunks[0].sample_rate, np.concatenate([c.audio_int16_array for c in chunks])
