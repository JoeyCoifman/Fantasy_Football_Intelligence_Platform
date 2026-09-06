"""Shared constants for the Fantasy IQ Analytics Engine."""

SUPPORTED_FANTASY_POSITIONS: tuple[str, ...] = (
    "QB",
    "RB",
    "WR",
    "TE",
    "DST",
    "K",
)

OFFENSIVE_FANTASY_POSITIONS: tuple[str, ...] = (
    "QB",
    "RB",
    "WR",
    "TE",
)

FLEX_ELIGIBLE_POSITIONS: frozenset[str] = frozenset(
    {
        "RB",
        "WR",
        "TE",
    }
)

DEFAULT_EXPECTED_GAMES = 17

BASE_VALUE_SCALE = 8.0

STARTER_REQUIREMENTS: dict[str, int] = {
    "QB": 1,
    "RB": 2,
    "WR": 2,
    "TE": 1,
    "DST": 1,
    "K": 1,
}

POSITION_PRIORITY_WEIGHTS: dict[str, float] = {
    "RB": 1.25,
    "WR": 1.25,
    "QB": 0.75,
    "TE": 0.65,
    "DST": 0.10,
    "K": 0.08,
}

POSITION_OVERLOAD_THRESHOLDS: dict[str, int] = {
    "QB": 2,
    "RB": 5,
    "WR": 5,
    "TE": 2,
    "DST": 1,
    "K": 1,
}

POSITION_OVERLOAD_PENALTIES: dict[str, float] = {
    "QB": 4.0,
    "RB": 2.0,
    "WR": 2.0,
    "TE": 3.0,
    "DST": 6.0,
    "K": 6.0,
}
