import io
from dotenv import load_dotenv
import os
from groq import Groq
import speech_recognition as sr
from faster_whisper import WhisperModel
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")


TRANSCRIPTION_HINT = (
    "The speaker talks mostly in English but sometimes says Romanian song titles, "
    "artist names, or words. Transcribe Romanian names and titles accurately, "
    "keeping Romanian diacritics if present."
)


class TarsListener:
    """
    transcrie prin groq (whisper-large-v3-turbo) ca varianta principala, cu fallback
    pe faster-whisper local daca groq nu raspunde
    modelul local se incarca lazy 
    """

    def __init__(self, language=None, fallback_model_size="small", fallback_device="cuda"):
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.client = Groq(api_key=api_key)
        self.language = language

        self.fallback_model_size = fallback_model_size
        self.fallback_device = fallback_device
        self.fallback_model = None  

        with self.microphone as source:
            print("[VOICE] Calibrating for ambient noise, stay quiet for a sec...")
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
        print("[VOICE] Ready.")

    def _get_fallback_model(self):
        if self.fallback_model is None:
            compute_type = "float16" if self.fallback_device == "cuda" else "int8"
            print(f"[VOICE] Loading local fallback whisper ({self.fallback_model_size}) on {self.fallback_device}...")
            self.fallback_model = WhisperModel(
                self.fallback_model_size, device=self.fallback_device, compute_type=compute_type
            )
        return self.fallback_model

    def _transcribe_groq(self, wav_bytes):
        transcription = self.client.audio.transcriptions.create(
            file=("speech.wav", wav_bytes),
            model="whisper-large-v3-turbo",
            language=self.language,
            prompt=TRANSCRIPTION_HINT,
            response_format="text",
        )
        return transcription.strip() if isinstance(transcription, str) else transcription.text.strip()

    def _transcribe_local(self, wav_bytes):
        model = self._get_fallback_model()
        segments, info = model.transcribe(
            io.BytesIO(wav_bytes), language=self.language, initial_prompt=TRANSCRIPTION_HINT
        )
        text = " ".join(seg.text for seg in segments).strip()
        print(f"[VOICE] (fallback local) Detected language: {info.language} ({info.language_probability:.0%})")
        return text

    def listen_once(self, phrase_time_limit=15):
        """Asculta pana cand Cristi tace, apoi transcrie. Returneaza text sau ''."""
        with self.microphone as source:
            print("[VOICE] Listening...")
            try:
                audio = self.recognizer.listen(source, timeout=8, phrase_time_limit=phrase_time_limit)
            except sr.WaitTimeoutError:
                return ""

        wav_bytes = audio.get_wav_data()

        try:
            return self._transcribe_groq(wav_bytes)
        except Exception as e:
            print(f"[VOICE] Groq transcription failed ({e}), falling back to local whisper...")
            try:
                return self._transcribe_local(wav_bytes)
            except Exception as e2:
                print(f"[VOICE] Local fallback also failed: {e2}")
                return ""