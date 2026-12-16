"""Golden values for Tool A at as-of 2026-12-10.

Source: spec/design.md section 9.3, produced by the independent script
analysis/oracle_A.py (not imported here). If code and these values disagree,
report both; do not edit either to make a test pass.
"""
from fractions import Fraction

SOURCE_SHA256 = {
    "coachees.csv": "16909177a627b0c71c716e34ab7e9dfdbd1a041dfd477507d2d53393f3658d4c",
    "coaches.csv": "0e295a01b2e2b13a6ed86b379a5e9b90524e7feb54ba6ecf17b325577b11d300",
    "goals.csv": "0ec7714cbefdfe3d47bb26ee09a78e787edd0dd7aae9c9cf055f42e59ba592c6",
    "sessions.csv": "9b81a4b6db3e77804f53a551f6e5f79d81c9667bfb4e8e2debcc715197c591ab",
}

RAW_COUNTS = {"coachees": 22, "coaches": 4, "goals": 50, "sessions": 245}
KEPT_COUNTS = {"coachees": 21, "coaches": 4, "goals": 49, "sessions": 243}
ISSUE_IDS = ["A1", "A2", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11", "A12", "A13", "A14", "A15"]

# coachee GAS rounded to 2 decimals (oracle output)
COACHEE_GAS_2DP = {
    "CE01": 1.5, "CE02": 1.0, "CE03": 1.67, "CE04": 1.0, "CE05": 1.5, "CE06": 1.0, "CE07": 1.0,
    "CE08": 0.0, "CE09": 1.33, "CE10": 1.5, "CE11": 0.5, "CE12": 1.0, "CE13": 1.5, "CE14": 1.0,
    "CE15": 1.67, "CE16": 1.0, "CE17": 1.5, "CE18": 1.0, "CE19": 1.0, "CE20": 1.5, "CE21": 1.33,
}
MEAN_OF_COACHEE_GAS_4DP = 1.1667
SHARE_AT_OR_ABOVE_ZERO = (21, 21)
LATEST_DISTRIBUTION = {2: 23, 1: 12, 0: 14}  # 49 goals

GOAL_LATEST = {"G005": 2, "G012": 0, "G025": 1}
GOAL_HISTORY = {"G005": [0, 0, 1, 2], "G012": [-2, -1, 0, 0], "G025": [0, 0, 1, 1]}
GOAL_TREND = {"G005": 1, "G012": 0, "G025": 0, "G017": 0, "G018": 0}

FLAGS = {
    "NO_SESSION_28D": {"CE05", "CE12"},
    "NO_RATING_CHANGE_3": {"CE08"},
    "LOW_COMMITMENTS": {"CE14"},
    "ESCALATION": {"CE02", "CE17"},
    "OVER_CASELOAD": {"C04"},
}
CASELOADS = {"C01": 5, "C02": 5, "C03": 4, "C04": 6, "C05": 1}
TRACK_COUNTS = {"None": 11, "Emiratisation": 6, "Saudisation": 4}
