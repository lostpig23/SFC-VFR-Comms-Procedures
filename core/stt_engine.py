import io
import os
import tempfile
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

    # Option 1: Cloud API (ideal for Streamlit Community Cloud low-RAM instances)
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

    # Option 2: Local faster-whisper execution
    model = _load_local_whisper()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        segments, _ = model.transcribe(
            tmp_path,
            beam_size=5,
            initial_prompt=AVIATION_PROMPT,
            vad_filter=True,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
