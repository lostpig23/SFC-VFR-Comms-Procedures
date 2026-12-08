import random
import streamlit as st
from core.tts_engine import AUSTRALIAN_ATC_VOICES, generate_atc_audio
from core.stt_engine import transcribe_pilot_audio
from core.evaluator import evaluate_transmission
from scenarios.airfields import build_scenarios

st.set_page_config(
    page_title="SFC VFR Radio Comms Trainer",
    page_icon="🎙️",
    layout="wide",
)

# Subtle cockpit styling
st.markdown(
    """
    <style>
    .freq-badge {
        background-color: #111827;
        color: #10B981;
        font-family: monospace;
        font-size: 1.15rem;
        font-weight: 700;
        padding: 0.35rem 0.75rem;
        border-radius: 6px;
        border: 1px solid #374151;
        display: inline-block;
    }
    .situation-box {
        background-color: #1E293B;
        color: #F8FAFC;
        padding: 1rem 1.2rem;
        border-left: 4px solid #38BDF8;
        border-radius: 6px;
        margin-bottom: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def init_session():
    if "airfield" not in st.session_state:
        st.session_state.airfield = "YPJT"
    if "callsign" not in st.session_state:
        st.session_state.callsign = "YGW"
    if "atis_code" not in st.session_state:
        st.session_state.atis_code = "Bravo"
    if "scenarios" not in st.session_state:
        st.session_state.scenarios = build_scenarios(
            st.session_state.airfield,
            st.session_state.callsign,
            st.session_state.atis_code,
        )
    if "scenario_idx" not in st.session_state:
        st.session_state.scenario_idx = 0
    if "attempt_counter" not in st.session_state:
        st.session_state.attempt_counter = 0
    if "atc_audio_cache" not in st.session_state:
        st.session_state.atc_audio_cache = {}
    if "last_result" not in st.session_state:
        st.session_state.last_result = None
    if "score_history" not in st.session_state:
        st.session_state.score_history = []


def reset_drill_state(new_airfield: str, new_callsign: str, new_atis: str):
    st.session_state.airfield = new_airfield
    st.session_state.callsign = new_callsign
    st.session_state.atis_code = new_atis
    st.session_state.scenarios = build_scenarios(new_airfield, new_callsign, new_atis)
    st.session_state.scenario_idx = 0
    st.session_state.attempt_counter += 1
    st.session_state.atc_audio_cache = {}
    st.session_state.last_result = None


init_session()

# Sidebar: Training Area & Sortie Configuration
with st.sidebar:
    st.header("✈️ Sortie Configuration")

    airfield_choice = st.radio(
        "Training Airfield",
        options=["YPJT", "YSTW"],
        format_func=lambda x: "Jandakot (YPJT)" if x == "YPJT" else "Tamworth (YSTW)",
        index=0 if st.session_state.airfield == "YPJT" else 1,
    )

    callsign_options = ["YGW", "YGA", "YGQ", "YGF"]
    callsign_choice = st.selectbox(
        "Aircraft Callsign (C172)",
        options=callsign_options,
        index=callsign_options.index(st.session_state.callsign)
        if st.session_state.callsign in callsign_options
        else 0,
    )

    atis_options = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot"]
    atis_choice = st.selectbox(
        "Current ATIS Code",
        options=atis_options,
        index=atis_options.index(st.session_state.atis_code),
    )

    voice_label = st.selectbox("ATC Controller Voice", options=list(AUSTRALIAN_ATC_VOICES.keys()))
    selected_voice = AUSTRALIAN_ATC_VOICES[voice_label]

    col_apply, col_rand = st.columns(2)
    with col_apply:
        if st.button("Apply / Reset", use_container_width=True):
            reset_drill_state(airfield_choice, callsign_choice, atis_choice)
            st.rerun()
    with col_rand:
        if st.button("Randomize", use_container_width=True):
            rand_cs = random.choice(callsign_options)
            rand_atis = random.choice(atis_options)
            reset_drill_state(airfield_choice, rand_cs, rand_atis)
            st.rerun()

    st.divider()
    st.subheader("📡 Airfield Frequencies")
    if airfield_choice == "YPJT":
        st.markdown("- **ATIS:** `128.65`\n- **Ground:** `124.30`\n- **Tower:** `118.10` / `119.40`")
    else:
        st.markdown("- **ATIS:** `123.800`\n- **Ground:** `121.900`\n- **Tower:** `118.250`")

    if st.session_state.score_history:
        avg_score = sum(st.session_state.score_history) / len(st.session_state.score_history)
        st.metric("Session Average", f"{avg_score:.0f}%", f"{len(st.session_state.score_history)} calls")

# Main Cockpit Area
st.title("🎙️ VFR Radio Comms Trainer")

scenarios = st.session_state.scenarios
idx = st.session_state.scenario_idx
current = scenarios[idx]

# Scenario selector bar
nav_col1, nav_col2, nav_col3 = st.columns([1, 4, 1])
with nav_col1:
    if st.button("⬅️ Previous", disabled=(idx == 0), use_container_width=True):
        st.session_state.scenario_idx -= 1
        st.session_state.attempt_counter += 1
        st.session_state.last_result = None
        st.rerun()

with nav_col2:
    selected_title = st.selectbox(
        "Select Procedure",
        options=range(len(scenarios)),
        format_func=lambda i: f"[{scenarios[i].category}] {scenarios[i].title}",
        index=idx,
        label_visibility="collapsed",
    )
    if selected_title != idx:
        st.session_state.scenario_idx = selected_title
        st.session_state.attempt_counter += 1
        st.session_state.last_result = None
        st.rerun()

with nav_col3:
    if st.button("Next ➡️", disabled=(idx == len(scenarios) - 1), use_container_width=True):
        st.session_state.scenario_idx += 1
        st.session_state.attempt_counter += 1
        st.session_state.last_result = None
        st.rerun()

st.divider()

# Active Radio Panel
head_left, head_right = st.columns([3, 2])
with head_left:
    st.subheader(f"{current.airfield_name} — {current.title}")
with head_right:
    st.markdown(
        f'<div style="text-align:right;"><span class="freq-badge">ACTIVE: {current.station.upper()} {current.frequency}</span></div>',
        unsafe_allow_html=True,
    )

st.markdown(
    f'<div class="situation-box"><strong>COCKPIT SITUATION:</strong> {current.situation}<br>'
    f'<strong>CALLSIGN:</strong> <code>{current.callsign}</code> &nbsp;|&nbsp; '
    f'<strong>ATIS:</strong> <code>{st.session_state.atis_code.upper()}</code></div>',
    unsafe_allow_html=True,
)

# Step 1: ATC Challenge Audio (if applicable)
st.markdown("### 1. Listen / Monitor Frequency")
if current.atc_prompt:
    cache_key = f"{current.id}_{current.atc_prompt}_{selected_voice}"
    if cache_key not in st.session_state.atc_audio_cache:
        st.session_state.atc_audio_cache[cache_key] = generate_atc_audio(
            current.atc_prompt, voice=selected_voice
        )

    audio_bytes = st.session_state.atc_audio_cache[cache_key]
    st.audio(audio_bytes, format="audio/mp3", autoplay=True)

    with st.expander("Show ATC Transcript (Hide for realistic ear training)"):
        st.info(f"**{current.station}:** \"{current.atc_prompt}\"")
else:
    st.success(
        f"**Pilot-Initiated Transmission:** Frequency is clear on **{current.frequency}**. "
        f"Initiate the call to **{current.station}**."
    )

# Step 2: Push-To-Talk Microphone Input
st.markdown("### 2. Push-To-Talk (PTT) — Transmit Your Call")

ptt_col, trap_col = st.columns([3, 1])
with ptt_col:
    recorded_audio = st.audio_input(
        "Click the microphone to transmit, then click stop when finished:",
        key=f"ptt_{current.id}_{st.session_state.attempt_counter}",
    )

with trap_col:
    if current.expect_silence:
        st.write("")
        st.write("")
        if st.button("🤐 Hold Radio Silence (Verify)", use_container_width=True):
            st.session_state.last_result = evaluate_transmission(
                raw_transcript="",
                expected_phraseology=current.expected_pilot_call,
                mandatory_elements=current.mandatory_elements,
                callsign=current.callsign,
                expect_silence=True,
            )
            st.session_state.score_history.append(st.session_state.last_result.score)

if recorded_audio is not None:
    if st.button("📡 Evaluate Transmission", type="primary"):
        with st.spinner("Transcribing and checking readback items..."):
            raw_bytes = recorded_audio.read()
            transcript = transcribe_pilot_audio(raw_bytes)
            result = evaluate_transmission(
                raw_transcript=transcript,
                expected_phraseology=current.expected_pilot_call,
                mandatory_elements=current.mandatory_elements,
                callsign=current.callsign,
                expect_silence=current.expect_silence,
                require_callsign_at_end=current.require_callsign_at_end,
            )
            st.session_state.last_result = result
            st.session_state.score_history.append(result.score)

# Step 3: Evaluation & Debrief
if st.session_state.last_result is not None:
    res = st.session_state.last_result
    st.divider()
    st.markdown("### 3. Instructor Debrief")

    if res.passed:
        st.success(f"**PASS ({res.score}%)** — Ready for next call.")
    else:
        st.error(f"**REPEAT TRANSMISSION ({res.score}%)**")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Your Transcribed Call:**")
        st.code(res.raw_transcript or "(No speech)", language="text")
        if res.normalized_transcript:
            st.caption(f"Normalized aviation tokens: `{res.normalized_transcript}`")

    with c2:
        st.markdown("**SFC Standard Phraseology:**")
        st.code(current.expected_pilot_call, language="text")

    for msg in res.feedback:
        st.write(f"- {msg}")

    if res.matched_items:
        st.markdown("**Verified Items:** " + " · ".join(f"✅ {m}" for m in res.matched_items))
    if res.missing_items:
        st.markdown("**Missing Items:** " + " · ".join(f"❌ {m}" for m in res.missing_items))

    if current.sop_note:
        st.info(f"**SOP Note:** {current.sop_note}")
