from dataclasses import dataclass, field
from rapidfuzz import fuzz
from core.normalizer import normalize_aviation_text


@dataclass
class EvaluationResult:
    passed: bool
    score: int
    raw_transcript: str
    normalized_transcript: str
    matched_items: list[str] = field(default_factory=list)
    missing_items: list[str] = field(default_factory=list)
    feedback: list[str] = field(default_factory=list)


def evaluate_transmission(
    raw_transcript: str,
    expected_phraseology: str,
    mandatory_elements: list[dict],
    callsign: str,
    expect_silence: bool = False,
    require_callsign_at_end: bool = False,
) -> EvaluationResult:
    """Grade a pilot's radio transmission against SFC VFR SOP requirements."""
    norm_user = normalize_aviation_text(raw_transcript)
    norm_expected = normalize_aviation_text(expected_phraseology)
    cs_norm = normalize_aviation_text(callsign)

    # Special rule: ATC transmitted "Standby" -> Pilot must NOT transmit
    if expect_silence:
        if not norm_user:
            return EvaluationResult(
                passed=True,
                score=100,
                raw_transcript="(Silence — no transmission)",
                normalized_transcript="",
                matched_items=["Maintained radio silence on 'Standby'"],
                feedback=["Correct. Do not respond when ATC instructs 'Standby'."],
            )
        return EvaluationResult(
            passed=False,
            score=0,
            raw_transcript=raw_transcript,
            normalized_transcript=norm_user,
            missing_items=["Radio silence required"],
            feedback=["SOP Violation: ATC instructed 'Standby'. Do not transmit back."],
        )

    if not norm_user:
        return EvaluationResult(
            passed=False,
            score=0,
            raw_transcript="",
            normalized_transcript="",
            missing_items=["No speech detected"],
            feedback=["No audio detected. Press record, speak clearly, and stop recording."],
        )

    matched = []
    missing = []
    feedback = []

    # Check mandatory readback / call elements
    for item in mandatory_elements:
        label = item["label"]
        keywords = [normalize_aviation_text(k) for k in item["keywords"]]
        if any(kw in norm_user for kw in keywords):
            matched.append(label)
        else:
            missing.append(label)

    # Check callsign presence and placement
    has_callsign = cs_norm in norm_user
    if not has_callsign:
        feedback.append(f"Missing aircraft callsign ({callsign.upper()}).")
    elif require_callsign_at_end and not norm_user.endswith(cs_norm):
        feedback.append(
            f"Readback convention: Place your callsign ({callsign.upper()}) at the end of a readback."
        )

    # Compute weighted score (70% mandatory elements, 30% phraseology match)
    if mandatory_elements:
        mandatory_ratio = len(matched) / len(mandatory_elements)
    else:
        mandatory_ratio = 1.0

    phrase_similarity = fuzz.token_set_ratio(norm_user, norm_expected) / 100.0
    score = int(round((mandatory_ratio * 0.75 + phrase_similarity * 0.25) * 100))

    passed = (len(missing) == 0) and has_callsign and score >= 75

    if passed and not feedback:
        feedback.append("Standard readback/call complete. All mandatory items included.")
    elif missing:
        feedback.append(
            "Mandatory items omitted: " + ", ".join(missing) + "."
        )

    return EvaluationResult(
        passed=passed,
        score=score,
        raw_transcript=raw_transcript,
        normalized_transcript=norm_user,
        matched_items=matched,
        missing_items=missing,
        feedback=feedback,
    )
