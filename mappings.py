"""In-memory mapping store for two-way (client-hosted) masking.

All numbers are loaded from environment variables (a local ``.env`` file is read
automatically via python-dotenv), so no real numbers live in the source code.
Copy ``.env.example`` to ``.env`` and fill in your own values.

Two masking numbers are provisioned per FE<->Customer relationship:

  M1  -> used by the FE to reach the Customer   (FE  dials M1)
  M2  -> used by the Customer to reach the FE   (Cust dials M2)

Cross-mapped caller ID: when the agent dials M1, the customer is shown M2;
when the customer dials M2, the agent is shown M1. So each party always sees a
single, consistent masking number for the other. Only *registered* real numbers
are allowed to use a masking number (the trade-off of this flavour).
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# All values come from the environment, with safe placeholder defaults so the
# project runs and tests pass out-of-the-box. Override them in .env.
FE = os.environ.get("FE", "918888800001")              # field agent real number
CUSTOMER = os.environ.get("CUSTOMER", "918888800002")  # customer real number
M1 = os.environ.get("M1", "919000000001")              # masking: FE -> Customer
M2 = os.environ.get("M2", "919000000002")              # masking: Customer -> FE


@dataclass
class Leg:
    """One direction of a two-way mapping."""
    masking_number: str   # the number that was dialled (the `To`)
    allowed_caller: str   # only this registered real number may use it
    destination: str      # the real number to bridge to
    caller_id_shown: str  # the masking number the destination should SEE


# masking_number -> Leg.  Keyed by the number that was *dialled* (the `To`).
# Cross-mapped caller ID: dial M1 -> customer sees M2; dial M2 -> agent sees M1.
MAPPINGS: dict[str, Leg] = {
    M1: Leg(masking_number=M1, allowed_caller=FE, destination=CUSTOMER, caller_id_shown=M2),
    M2: Leg(masking_number=M2, allowed_caller=CUSTOMER, destination=FE, caller_id_shown=M1),
}


def _norm(number: str) -> str:
    """Normalise a phone number for comparison: keep digits only, then take the
    last 10 digits. This makes matching tolerant of '+', spaces, leading 0, and
    whether or not the country code (91) is present."""
    digits = "".join(c for c in (number or "") if c.isdigit())
    return digits[-10:] if len(digits) >= 10 else digits


# Pre-normalise the mapping keys so lookups are format-independent.
_NORM_MAPPINGS = {_norm(k): v for k, v in MAPPINGS.items()}


def resolve(to_number: str, from_number: str) -> Leg | None:
    """Return the Leg if `to_number` is a known masking number AND `from_number`
    is the registered caller for that leg; otherwise None. Matching is tolerant
    of phone-number formatting differences (see `_norm`)."""
    leg = _NORM_MAPPINGS.get(_norm(to_number))
    if leg is None or _norm(leg.allowed_caller) != _norm(from_number):
        return None
    return leg
