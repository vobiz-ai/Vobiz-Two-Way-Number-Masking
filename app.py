"""Strategy 1 — Two-way mapping (hosted by client).

The client backend owns a static table of masking numbers. When a registered
party dials a masking number, Vobiz hits this `/answer` webhook; we look up the
fixed mapping and return a <Dial> that bridges to the other real number, using
the masking number as caller ID so neither side sees the other.

Run:  uvicorn app:app --reload --port 8001
"""
from __future__ import annotations

from fastapi import FastAPI, Form, Response

import mappings
from vobiz_xml import dial, hangup, response, speak

app = FastAPI(title="Vobiz masking — two-way (client-hosted)")

XML = "application/xml"


@app.post("/answer")
async def answer(
    From: str = Form(...),
    To: str = Form(...),
    CallUUID: str = Form(default=""),
    Direction: str = Form(default=""),
    CallStatus: str = Form(default=""),
) -> Response:
    """Vobiz POSTs call details here when a masking number is dialled."""
    print(f"[ANSWER] From={From!r} To={To!r} Direction={Direction!r} "
          f"CallStatus={CallStatus!r} CallUUID={CallUUID!r}", flush=True)
    leg = mappings.resolve(to_number=To, from_number=From)
    if leg is None:
        print(f"[ANSWER] REJECTED: no mapping for To={To!r} from From={From!r}", flush=True)
        # Unknown masking number or caller not registered for this leg.
        xml = response(
            speak("Sorry, this number is not authorised for your account."),
            hangup(reason="rejected"),
        )
        return Response(content=xml, media_type=XML)

    print(f"[ANSWER] BRIDGE: dial {leg.destination} showing callerId "
          f"{leg.caller_id_shown}", flush=True)
    xml = response(
        dial(leg.destination, caller_id=leg.caller_id_shown, timeout=30),
    )
    return Response(content=xml, media_type=XML)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "strategy": "two-way-client-hosted"}
