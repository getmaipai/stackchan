"""One error for every refusal in the language coach: the message says what went wrong and what to do, and the dashboard shows it as written."""

from __future__ import annotations


class CoachError(ValueError):
    pass
