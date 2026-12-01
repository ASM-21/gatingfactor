"""Tracker configuration.

Nothing here names a utility. The electric distribution company to watch is a
user setting (``company``), empty by default, so the tool is reusable and the
repository carries no single-utility framing.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

# Case-insensitive phrases. Short acronyms go in ACRONYMS instead, where they
# are matched case-sensitively on word boundaries: matched case-insensitively,
# "DER" would hit "order", "under" and "considered".
DEFAULT_KEYWORDS = [
    "interconnection",
    "tariff",
    "net metering",
    "distributed energy resource",
    "hosting capacity",
    "rulemaking",
]
DEFAULT_ACRONYMS = ["DER", "DERs"]


@dataclass
class TrackerConfig:
    keywords: list[str] = field(default_factory=lambda: list(DEFAULT_KEYWORDS))
    acronyms: list[str] = field(default_factory=lambda: list(DEFAULT_ACRONYMS))
    company: str = ""                     # set by the user; never defaulted
    docket_numbers: list[str] = field(default_factory=list)  # always included
    min_seconds_between_requests: float = 10.0
    user_agent: str = "gatingfactor-docket-tracker/0.1 (personal research)"
    database: str = "dockets.sqlite"

    def all_terms(self) -> list[str]:
        terms = list(self.keywords)
        if self.company.strip():
            terms.append(self.company.strip())
        return terms

    @classmethod
    def load(cls, path: Path | None) -> "TrackerConfig":
        if path is None:
            return cls()
        return cls(**json.loads(Path(path).read_text()))
