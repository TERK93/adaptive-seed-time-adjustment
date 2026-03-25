from dataclasses import dataclass, asdict
from typing import Literal


DataSource = Literal["manual", "watch", "garmin"]
AdjustmentBand = Literal["small", "moderate", "large"]
RecommendationStatus = Literal[
    "no_change",
    "partial_adjustment",
    "capped_adjustment"
]


def convert_time_to_seconds(time_value: str) -> float:
    """
    Convert a time string in m:ss format to total seconds.

    Example:
    '1:30'   -> 90.0
    '1:29.5' -> 89.5
    """
    minutes, seconds = time_value.strip().split(":")
    return int(minutes) * 60 + float(seconds)


def convert_seconds_to_time(total_seconds: float) -> str:
    """
    Convert total seconds to m:ss.t format.

    Example:
    90.0 -> '1:30.0'
    89.5 -> '1:29.5'
    """
    minutes = int(total_seconds) // 60
    seconds = total_seconds - minutes * 60
    return f"{minutes}:{seconds:04.1f}"


def determine_adjustment_band(time_difference_pct: float) -> AdjustmentBand:
    """
    Classify the observed change relative to baseline seed time.

    Rules:
    - <= 3% difference  -> small    (likely noise, ignore)
    - <= 10% difference -> moderate (partial adjustment)
    - >  10% difference -> large    (capped adjustment)
    """
    absolute_difference_pct = abs(time_difference_pct)

    if absolute_difference_pct <= 0.03:
        return "small"
    if absolute_difference_pct <= 0.10:
        return "moderate"
    return "large"


def get_source_reliability(data_source: DataSource) -> float:
    """
    Assign a reliability weight to the input source.

    Manual (coach-timed) is treated as the most reliable source —
    it represents a deliberate, verified measurement. Watch is self-reported
    and slightly less consistent. Garmin auto-detection is subject to turn
    errors, lane crowding, and sensor dropout, so it carries the lowest weight.

    These values are assumptions for the MVP and can be tuned later.
    """
    source_reliability_map = {
        "manual": 1.00,
        "watch":  0.85,
        "garmin": 0.70,
    }
    return source_reliability_map[data_source]


@dataclass
class SeedTimeRecommendation:
    baseline_seed_time_sec: float
    observed_test_time_sec: float
    data_source: DataSource
    source_reliability: float
    time_difference_sec: float
    time_difference_pct: float
    adjustment_band: AdjustmentBand
    recommended_seed_time_sec: float
    adjustment_applied_sec: float
    recommendation_status: RecommendationStatus
    recommendation_reason: str

    def to_dict(self) -> dict:
        result = asdict(self)
        result["baseline_seed_time"] = convert_seconds_to_time(self.baseline_seed_time_sec)
        result["observed_test_time"] = convert_seconds_to_time(self.observed_test_time_sec)
        result["recommended_seed_time"] = convert_seconds_to_time(self.recommended_seed_time_sec)
        result["time_difference_pct"] = round(self.time_difference_pct * 100, 1)
        return result


def calculate_recommended_seed_time(
    baseline_seed_time_sec: float,
    observed_test_time_sec: float,
    data_source: DataSource,
) -> SeedTimeRecommendation:
    """
    Translate a newly observed test result into a recommended seed time.

    Design principles:
    - Seed time is a training reference, not a maximum-performance value
    - Test results may represent peak effort
    - Changes should be smoothed, not fully absorbed
    - Manual inputs are treated as most reliable (coach-verified)
    - Adjustments work in both directions (improvement and decline)
    - Large adjustments are capped as a percentage of seed time,
      so the cap scales correctly across short and long events
    """
    if data_source not in {"manual", "watch", "garmin"}:
        raise ValueError("data_source must be one of: manual, watch, garmin")

    source_reliability = get_source_reliability(data_source)

    # Positive value = observed test is faster than baseline
    # Negative value = observed test is slower than baseline
    time_difference_sec = baseline_seed_time_sec - observed_test_time_sec
    time_difference_pct = time_difference_sec / baseline_seed_time_sec

    adjustment_band = determine_adjustment_band(time_difference_pct)

    if adjustment_band == "small":
        recommended_seed_time_sec = baseline_seed_time_sec
        adjustment_applied_sec = 0.0
        recommendation_status = "no_change"
        recommendation_reason = (
            "Observed result is within normal variation. "
            "No seed time update is recommended."
        )

    elif adjustment_band == "moderate":
        base_adjustment_factor = 0.50
        effective_adjustment_factor = base_adjustment_factor * source_reliability

        adjustment_applied_sec = round(
            abs(time_difference_sec) * effective_adjustment_factor, 1
        )

        if time_difference_sec > 0:
            recommended_seed_time_sec = baseline_seed_time_sec - adjustment_applied_sec
        else:
            recommended_seed_time_sec = baseline_seed_time_sec + adjustment_applied_sec

        recommendation_status = "partial_adjustment"
        recommendation_reason = (
            "Observed result shows a moderate change relative to baseline. "
            "A partial seed time adjustment is recommended."
        )

    else:
        base_adjustment_factor = 0.40
        effective_adjustment_factor = base_adjustment_factor * source_reliability

        raw_adjustment = abs(time_difference_sec) * effective_adjustment_factor

        # Cap is expressed as a percentage of seed time so it scales correctly
        # across short sprints and longer distance events.
        max_adjustment = baseline_seed_time_sec * 0.07
        adjustment_applied_sec = round(min(raw_adjustment, max_adjustment), 1)

        if time_difference_sec > 0:
            recommended_seed_time_sec = baseline_seed_time_sec - adjustment_applied_sec
        else:
            recommended_seed_time_sec = baseline_seed_time_sec + adjustment_applied_sec

        recommendation_status = "capped_adjustment"
        recommendation_reason = (
            "Observed result shows a large change relative to baseline. "
            "The update is capped to avoid overreacting to a single result."
        )

    return SeedTimeRecommendation(
        baseline_seed_time_sec=baseline_seed_time_sec,
        observed_test_time_sec=observed_test_time_sec,
        data_source=data_source,
        source_reliability=source_reliability,
        time_difference_sec=time_difference_sec,
        time_difference_pct=time_difference_pct,
        adjustment_band=adjustment_band,
        recommended_seed_time_sec=recommended_seed_time_sec,
        adjustment_applied_sec=adjustment_applied_sec,
        recommendation_status=recommendation_status,
        recommendation_reason=recommendation_reason,
    )


def print_seed_time_recommendation(result: SeedTimeRecommendation) -> None:
    """
    Print a readable summary for quick testing in the terminal.
    """
    print("\nAdaptive Seed Time Engine")
    print("-" * 50)
    print(f"Baseline seed time       : {convert_seconds_to_time(result.baseline_seed_time_sec)}")
    print(f"Observed test time       : {convert_seconds_to_time(result.observed_test_time_sec)}")
    print(f"Data source              : {result.data_source}")
    print(f"Source reliability       : {result.source_reliability}")
    print(f"Time difference (sec)    : {result.time_difference_sec}")
    print(f"Time difference (%)      : {round(result.time_difference_pct * 100, 1)}%")
    print(f"Adjustment band          : {result.adjustment_band}")
    print(f"Adjustment applied (sec) : {result.adjustment_applied_sec}")
    print(f"Recommended seed time    : {convert_seconds_to_time(result.recommended_seed_time_sec)}")
    print(f"Status                   : {result.recommendation_status}")
    print(f"Reason                   : {result.recommendation_reason}")
    print("-" * 50)


if __name__ == "__main__":
    test_cases = [
        ("1:30",   "1:28",   "manual"),   # small delta, no change
        ("1:30",   "1:22",   "manual"),   # moderate delta, partial adjustment
        ("1:30",   "1:10",   "manual"),   # large delta, capped
        ("1:30",   "1:10",   "watch"),    # large delta, lower reliability
        ("1:30",   "1:10",   "garmin"),   # large delta, lowest reliability
        ("1:30",   "1:38",   "manual"),   # decline, moderate
        ("1:30",   "1:45",   "garmin"),   # decline, large, garmin
        ("1:29.5", "1:27.3", "manual"),   # decimal times
    ]

    for baseline_seed_time, observed_test_time, data_source in test_cases:
        recommendation = calculate_recommended_seed_time(
            baseline_seed_time_sec=convert_time_to_seconds(baseline_seed_time),
            observed_test_time_sec=convert_time_to_seconds(observed_test_time),
            data_source=data_source,
        )
        print_seed_time_recommendation(recommendation)