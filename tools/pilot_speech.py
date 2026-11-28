"""Synthesize the French pilot locally and export sample-timed mouth cues."""

import argparse
import ctypes as ct
import json
import subprocess
import unicodedata
from pathlib import Path

DURATION_MS = 60_000
# Keep the second line inside the interaction section of the contractual timeline.
LINES = (
    (10_500, "Bonjour, je suis microAlbert. Aujourd’hui, nous allons découvrir "
             "comment un modèle de langage transforme une phrase en une succession de tokens."),
    (28_000, "Une question ? Où commence le prochain token ?"),
)

AUDIO_OUTPUT_SYNCHRONOUS = 2
INITIALIZE_PHONEME_EVENTS = 1
INITIALIZE_PHONEME_IPA = 2
EVENT_PHONEME = 7
POS_CHARACTER = 1
CHARS_UTF8 = 1
ENDPAUSE = 0x1000
RATE_PARAMETER = 1
WORDS_PER_MINUTE = 140

NEUTRAL = (0.0, 0.0, 0.0)
VISEME_GROUPS = (
    ("pauses et fermetures bilabiales", {"", "p", "b", "m"}, NEUTRAL),
    ("labiodentales", {"f", "v"}, (0.13, 0.0, 0.27)),
    ("voyelles ouvertes", {"a", "ɑ", "æ", "ɒ", "ʌ"}, (0.85, 0.04, 0.34)),
    ("voyelles mi-ouvertes", {"ɛ", "e"}, (0.54, 0.0, 0.67)),
    ("voyelles ouvertes arrondies", {"ɔ", "œ", "ɶ"}, (0.61, 0.77, 0.0)),
    ("voyelles fermées arrondies", {"o", "u", "y", "ø", "ʊ", "w", "ɥ"}, (0.29, 0.90, 0.0)),
    ("voyelles fermées étirées", {"i", "ɪ", "j"}, (0.24, 0.0, 0.91)),
    ("schwa", {"ə", "ɜ"}, (0.32, 0.18, 0.22)),
    ("diphthongue arrondie", {"əʊ"}, (0.45, 0.68, 0.0)),
    ("sibilantes", {"s", "z", "ʃ", "ʒ"}, (0.18, 0.11, 0.26)),
    ("autres consonnes", {"t", "d", "k", "g", "ɡ", "n", "ŋ", "ɲ", "l", "ʁ", "ɹ", "r", "h"},
     (0.20, 0.0, 0.12)),
)


class EventId(ct.Union):
    _fields_ = [
        ("number", ct.c_int),
        ("name", ct.c_char_p),
        ("phoneme", ct.c_char * 8),
    ]


class Event(ct.Structure):
    _fields_ = [
        ("type", ct.c_int),
        ("unique_identifier", ct.c_uint),
        ("text_position", ct.c_int),
        ("length", ct.c_int),
        ("audio_position", ct.c_int),
        ("sample", ct.c_int),
        ("user_data", ct.c_void_p),
        ("id", EventId),
    ]


SynthCallback = ct.CFUNCTYPE(ct.c_int, ct.POINTER(ct.c_short), ct.c_int, ct.POINTER(Event))


def bind(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


class SpeechSynthesizer:
    def __init__(self, data_parent=None):
        library = ct.CDLL("libespeak-ng.so.1")
        initialize = bind(library, "espeak_Initialize", ct.c_int, ct.c_int, ct.c_int,
                          ct.c_char_p, ct.c_int)
        self.close = bind(library, "espeak_Terminate", ct.c_int)
        set_voice = bind(library, "espeak_SetVoiceByName", ct.c_int, ct.c_char_p)
        set_parameter = bind(library, "espeak_SetParameter", ct.c_int,
                             ct.c_int, ct.c_int, ct.c_int)
        self.synth = bind(library, "espeak_Synth", ct.c_int, ct.c_char_p, ct.c_size_t,
                          ct.c_uint, ct.c_int, ct.c_uint, ct.c_uint,
                          ct.POINTER(ct.c_uint), ct.c_void_p)
        self.set_callback = bind(library, "espeak_SetSynthCallback", None, SynthCallback)
        info = bind(library, "espeak_Info", ct.c_char_p, ct.POINTER(ct.c_char_p))
        self.sample_rate = initialize(
            AUDIO_OUTPUT_SYNCHRONOUS, 0, bytes(data_parent) if data_parent else None,
            INITIALIZE_PHONEME_EVENTS | INITIALIZE_PHONEME_IPA,
        )
        if self.sample_rate < 1:
            raise RuntimeError("Les données locales eSpeak NG sont indisponibles.")
        if set_voice(b"fr") or set_parameter(RATE_PARAMETER, WORDS_PER_MINUTE, 0):
            self.close()
            raise RuntimeError("La voix française ou le débit demandé est indisponible.")
        self.version = info(None).decode("utf-8")

    def speak(self, text):
        pcm = bytearray()
        events = []
        callback_errors = []

        @SynthCallback
        def collect(wav, count, event_list):
            try:
                if wav and count:
                    pcm.extend(ct.string_at(wav, count * ct.sizeof(ct.c_short)))
                index = 0
                while event_list and event_list[index].type:
                    event = event_list[index]
                    if event.type == EVENT_PHONEME:
                        phone = event.id.phoneme.decode("utf-8")
                        if not phone.startswith("("):
                            events.append((event.sample, phone))
                    index += 1
            except (UnicodeDecodeError, ValueError) as error:
                callback_errors.append(str(error))
                return 1
            return 0

        self.set_callback(collect)
        utf8 = text.encode("utf-8")
        try:
            result = self.synth(utf8, len(utf8) + 1, 0, POS_CHARACTER, 0,
                                CHARS_UTF8 | ENDPAUSE, None, None)
        finally:
            # ctypes requires a zero-valued function pointer to clear the registered callback.
            self.set_callback(SynthCallback())
        if result or callback_errors or not pcm or not events:
            raise RuntimeError(f"Synthèse incomplète (code {result}, rappel {callback_errors}).")
        return pcm, events


def viseme(ipa):
    base_symbols = unicodedata.normalize("NFD", ipa)
    base_symbols = "".join(symbol for symbol in base_symbols if
                           unicodedata.category(symbol) != "Mn" and symbol not in "ˈˌː-")
    for name, symbols, shape in VISEME_GROUPS:
        if base_symbols in symbols:
            return name, shape
    raise ValueError(f"Phonème IPA sans visème documenté : {ipa!r}")


def cue(ms, shape):
    jaw, rounding, stretch = shape
    return {"ms": round(ms, 3), "jawOpen": jaw, "mouthRound": rounding, "mouthStretch": stretch}


def make_utterance(start_ms, text, pcm, events, sample_rate):
    sample_count = len(pcm) // 2
    # Later events at the same sample supersede explicit clause-boundary pauses.
    points = list(dict(events).items())
    if points != sorted(points) or points[0][0] < 0 or points[-1][0] > sample_count:
        raise RuntimeError("Les événements phonétiques ne suivent pas l’ordre de la piste PCM.")
    utterance_events = []
    cues = [cue(start_ms, NEUTRAL)]
    for index, (sample, ipa) in enumerate(points):
        stop = points[index + 1][0] if index + 1 < len(points) else sample_count
        group, shape = viseme(ipa)
        center = start_ms + (sample + stop) * 500 / sample_rate
        if stop > sample:
            cues.append(cue(center, shape))
        utterance_events.append({
            "ipa": ipa, "viseme": group, "relativeSample": sample, "endSample": stop,
            "startMs": round(start_ms + sample * 1000 / sample_rate, 3),
            "centerMs": round(center, 3),
        })
    end_ms = start_ms + sample_count * 1000 / sample_rate
    if end_ms > cues[-1]["ms"]:
        cues.append(cue(end_ms, NEUTRAL))
    return {"text": text, "startMs": start_ms, "endMs": round(end_ms, 3),
            "phonemes": utterance_events}, cues


def write_speech(output, data_parent=None):
    voice = SpeechSynthesizer(data_parent)
    try:
        sample_rate = voice.sample_rate
        pcm = bytearray(DURATION_MS * sample_rate // 1000 * 2)
        cues, utterances = [], []
        for (start_ms, line), end_limit in zip(LINES, (25_000, 40_000)):
            speech, events = voice.speak(line)
            utterance, line_cues = make_utterance(start_ms, line, speech, events, sample_rate)
            if utterance["endMs"] > end_limit:
                raise RuntimeError("La parole dépasse la section vidéo prévue.")
            offset = start_ms * sample_rate // 1000 * 2
            pcm[offset:offset + len(speech)] = speech
            utterances.append(utterance)
            cues.extend(line_cues)
        metadata = {
            "source": "synthèse locale déterministe eSpeak NG",
            "version": voice.version, "language": "fr", "wordsPerMinute": WORDS_PER_MINUTE,
            "durationMs": DURATION_MS, "sampleRate": sample_rate, "utterances": utterances,
            "mouthCues": cues,
        }
    finally:
        voice.close()
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "s16le", "-ar", str(sample_rate), "-ac", "1", "-i", "pipe:0",
        "-c:a", "flac", str(output / "speech.flac"),
    ], input=pcm, check=True)
    (output / "speech.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("evidence/P3"))
    parser.add_argument("--data-parent", type=Path,
                        help="Répertoire parent de espeak-ng-data si extrait localement.")
    args = parser.parse_args()
    metadata = write_speech(args.out, args.data_parent)
    print(json.dumps({
        "espeak": metadata["version"], "audio": str(args.out / "speech.flac"),
        "sampleRate": metadata["sampleRate"],
        "utterances": [{k: v for k, v in utterance.items() if k != "phonemes"}
                       for utterance in metadata["utterances"]],
        "cueCount": len(metadata["mouthCues"]),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
