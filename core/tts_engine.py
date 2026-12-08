import asyncio
import concurrent.futures
import edge_tts

AUSTRALIAN_ATC_VOICES = {
    "Male ATC (William - AU)": "en-AU-WilliamNeural",
    "Female ATC (Natasha - AU)": "en-AU-NatashaNeural",
}


async def _synthesize_async(text: str, voice: str, rate: str) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    audio_chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
    return bytes(audio_chunks)


def generate_atc_audio(
    text: str,
    voice: str = "en-AU-WilliamNeural",
    rate: str = "+8%",
) -> bytes:
    """Generate MP3 bytes for ATC transmissions safely inside Streamlit."""
    if not text.strip():
        return b""

    def _runner() -> bytes:
        return asyncio.run(_synthesize_async(text, voice, rate))

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_runner)
        return future.result()
