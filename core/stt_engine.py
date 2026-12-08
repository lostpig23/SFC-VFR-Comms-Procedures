import io
import os
import wave
import numpy as np
import streamlit as st

AVIATION_PROMPT = (
    "Jandakot Ground, Jandakot Tower, Tamworth Ground, Tamworth Tower, "
    "YGW, YGA, YGQ, YGF, Yankee Golf Whiskey, Yankee Golf Alpha, "
    "Cessna 172, dual, POB, information Alpha Bravo Charlie Delta Echo Foxtrot, "
    "Northern Apron, IFTT, Gate West, Yangebup Lake, Adventure World, Oakford, "
    "Forrestdale Lake, Duri Gap, Runup Bay Juliet, Runup Bay Lima, "
    "Bravo 1, Bravo 2, Bravo 3, Bravo 4, Juliet, Kilo, November, Mike, Lima, "
    "runway 06 left, runway 06 right, runway 12 right, runway 30 left, "
    "hold short, line up and wait, cleared for takeoff, cleared to land, "
    "touch and go, full stop, upwind, downwind, wilco, negative contact, traffic sighted."
)


def _wav_bytes_to_float32_16k(audio_bytes: bytes) -> np.ndarray:
    """Decode WAV bytes from st.audio_input into a 16kHz mono float32 array, bypassing PyAV."""
    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        sample_rate = wf.getframerate()
        raw_frames = wf.readframes(wf.getnframes())

    if sample_width == 2:
        audio = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 4:
        audio = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif sample_width == 1:
        audio = (np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sample_width} bytes")

    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)

    if sample_rate != 16000 and len(audio) > 0:
        target_length = int(round(len(audio) * 16000 / float(sample_rate)))
        old_idx = np.linspace(0, len(audio) - 1, num=len(audio))
        new_idx = np.linspace(0, len(audio) - 1, num=target_length)
        audio = np.interp(new_idx, old_idx, audio).astype(np.float32)

    return np.ascontiguousarray(audio, dtype=np.float32)


@st.cache_resource(show_spinner="Loading local Whisper speech recognition model...")
def _load_local_whisper():
    from faster_whisper import WhisperModel
    return WhisperModel("base.en", device="cpu", compute_type="int8")


def transcribe_pilot_audio(audio_bytes: bytes) -> str:
    """Transcribe recorded pilot microphone bytes to text."""
    if not audio_bytes:
        return ""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key and "OPENAI_API_KEY" in st.secrets:
        api_key = st.secrets["OPENAI_API_KEY"]

    # Option 1: Cloud API (if configured in Streamlit Secrets)
    if api_key:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        audio_file = io.BytesIO(audio_bytes)
        audio_file.name = "pilot_transmission.wav"
        transcript = client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            prompt=AVIATION_PROMPT,
            language="en",
        )
        return transcript.text.strip()

    # Option 2: Local faster-whisper using pre-decoded 16kHz NumPy array
    audio_array = _wav_bytes_to_float32_16k(audio_bytes)
    if audio_array.size == 0:
        return ""

    model = _load_local_whisper()
    segments, _ = model.transcribe(
        audio_array,
        beam_size=5,
        initial_prompt=AVIATION_PROMPT,
        vad_filter=True,
    )
    return " ".join(seg.text.strip() for seg in segments).strip()
