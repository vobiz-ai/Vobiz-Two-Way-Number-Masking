# Vobiz — Two-Way Number Masking

**Connect a field agent and a customer over a real phone call without ever exposing either person's phone number — using two [Vobiz](https://vobiz.ai) masking numbers and a small FastAPI backend.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg)](https://fastapi.tiangolo.com/)
[![Docs](https://img.shields.io/badge/Docs-docs.vobiz.ai-1f8b4c.svg)](https://docs.vobiz.ai)

> This is the **two-way mapping, client-hosted** flavour of Vobiz number masking,
> one of four reference implementations built and maintained by the Vobiz team.
> See [Choosing a masking strategy](#choosing-a-masking-strategy) to compare all
> four and pick the right one. This flavour has been verified end-to-end on live
> Vobiz numbers.

---

## Overview

Number masking lets two people speak on a real phone call without either of them
learning the other's phone number. A platform-owned number — a DID — sits in the
middle. Whoever dials it reaches the platform, which places a second call to the
other party and bridges the two legs, presenting a masking number as the caller
ID so the real numbers never reach either handset.

This repository implements the two-way, client-hosted flavour. Two masking
numbers are provisioned per relationship, one per direction: the agent dials
**M1** to reach the customer, and the customer dials **M2** to reach the agent.
Because the dialled number *is* the direction, resolution is a single
unambiguous table lookup with no session state and no PIN step. The caller ID is
cross-mapped, so the customer always sees M2 and the agent always sees M1 — each
party gets one stable identity for the other, which is what makes the arrangement
feel like an ordinary contact rather than a rotating unknown number.

The trade-off that pays for that simplicity is registration. Each masking number
is bound to exactly one authorised real caller, and a call from any other number
is rejected. That is a deliberate security property rather than an accident: the
masking number on its own is not enough to reach the protected party, because the
caller must also be dialling from a phone you already know about.

The moving parts are deliberately small. Vobiz owns the DIDs, terminates the
inbound call and performs the bridging. A FastAPI backend of about a hundred
lines holds the mapping table and answers one webhook with a short XML document.
There is no database and no per-call state, so every request is independent and
idempotent, and the service scales horizontally without any shared store. By the
end of the setup below you will have a Vobiz Application created over the REST
API, both DIDs attached to it, a local server exposed over an HTTPS tunnel, and a
real call bridged in both directions.

---

## Choosing a masking strategy

Four sibling repositories implement the same idea with different trade-offs. They
share the same `vobiz_xml.py` helpers and the same `setup_live.py` shape, so
moving between them is cheap. **This repository is the highlighted row.**

| Strategy | DIDs required | Who may call | State needed | Best for |
|----------|---------------|--------------|--------------|----------|
| **Two-way, client-hosted (this repo)** | **Two per pairing — one per direction** | **Only the two registered real numbers** | **None — static table** | **Long-lived agent ↔ customer relationships where both sides must be able to initiate** |
| [One-way (destination-based)](https://github.com/vobiz-ai/Vobiz-One-Way-Number-Masking) | One per destination | Anyone, from any phone | None — stateless lookup | A small, fixed set of protected people reachable by the general public |
| [Session-based two-way](https://github.com/vobiz-ai/Vobiz-Session-Based-Number-Masking) | A pool sized to peak concurrent conversations | Only the two numbers bound to the live session | Session store with a TTL | High volume, short-lived jobs — deliveries, rides, viewings |
| [PIN-based (single DID)](https://github.com/vobiz-ai/Vobiz-PIN-Based-Number-Masking) | Exactly one, for everybody | Anyone who knows a valid PIN, optionally allow-listed | None — PIN table | Many destinations reachable through one advertised number |

A quick way to choose: if the *pair* is the address, use two-way. If the number
**is** the address, use one-way. If the *job* is the address, use sessions. If
the *PIN* is the address, use PIN-based.

### Two numbers versus one number

This flavour uses **two** masking numbers, one per direction, so the dialled
number *is* the direction — an unambiguous one-line lookup and a consistent
identity for each party. Masking on a single number is possible, but then the
number alone cannot express direction, so it has to be disambiguated another way:

| Approach | How it resolves direction | Catch |
|----------|---------------------------|-------|
| **Two numbers (this repo)** | The dialled number = the direction | Costs two DIDs; registered numbers only |
| One number + caller check | By *who* is calling (`From`) | One pair at a time; needs a known caller ID |
| One number + PIN/IVR | Caller types a PIN that selects the destination | Adds a PIN step and rotation; scales on a single DID |
| Number pool + sessions | A temporary session per job, recycled | Needs session bookkeeping |

### Pros and cons of two-way, client-hosted masking

**Pros**
- Tight, explicit control over who may call whom.
- You own and keep all the mapping data — nothing about the relationship is
  stored off your infrastructure.
- Clean, consistent caller identity on both sides; no PIN friction.
- Stateless, idempotent webhook — easy to scale and safe under retries.

**Cons**
- Needs two DIDs per pairing pattern.
- Registered numbers only — callers must dial from a phone you know about.
- You host the lookup service, which has to be fast, online and reachable over
  HTTPS.

---

## What you can build with it

- **Field service and delivery.** Pair an assigned agent with the customer for
  the duration of a job. Either can call the other from the app or from their
  own dialler, and neither number is ever printed on a slip or shown on a screen.
- **Ride-hailing driver and rider contact.** Both parties need to initiate —
  the rider to say where they are standing, the driver to say they have arrived —
  and both are on known, registered phones.
- **Recruiter and candidate calls.** Give both sides a stable number to call back
  on throughout a hiring process without either disclosing a personal mobile.
- **Property agent and applicant.** A long-running relationship across many
  calls, where the applicant should reach the agent directly but the agent's
  mobile stays private.
- **Care coordinator and patient.** A registered patient reaches their assigned
  coordinator on a consistent number, and the coordinator's handset shows the
  clinic's masking number, not the patient's.
- **Regulated brokerage or advisory contact.** Where you must be able to prove
  exactly which two parties were connected, the mapping table is the record and
  it lives entirely on your side.

---

## How it works

A call has two legs. The **A-leg** is the inbound call from whoever dialled the
masking number. The **B-leg** is the outbound call Vobiz places to the other
party. Vobiz joins them and audio flows end to end, but neither handset sees the
other's number, because the only number presented is a masking DID.

The routing decision happens once, at answer time. Vobiz POSTs the call details
to your `answer_url`; your backend looks up `To`, checks that `From` is the
caller registered for that direction, and returns a `<Dial>` naming the other
party with `callerId` set to the *opposite* masking number.

```
Agent ──dial M1──► Vobiz ──POST /answer {From,To}──► Your backend
                                                     │ resolve(To, From):
                                                     │  • normalise digits
                                                     │  • check registered caller
                                                     │  • pick destination + caller ID
Agent ◄══ bridged ══ Vobiz ◄── <Dial callerId=M2><Number>customer</> ── backend
                      └─ dial customer AS M2 ─► Customer rings (sees M2) ─► talk
```

| Caller dials | Connected to | Caller ID shown |
|--------------|--------------|-----------------|
| **M1** (agent's masking number) | customer | **M2** |
| **M2** (customer's masking number) | agent | **M1** |

This **cross-mapped caller ID** means the customer always interacts with **M2**
and the agent always with **M1** — a clean, consistent identity for each side.
Caller ID must be a number you own (a Vobiz DID), which is exactly why the real
numbers can never leak.

Number matching is deliberately forgiving. `mappings._norm()` strips everything
that is not a digit and keeps the **last ten digits**, so a call arriving as
`8888800001` matches a stored `918888800001`, and formatting differences such as
spaces or a leading zero are absorbed. Mapping keys are pre-normalised at import
time, so lookups cost nothing at call time.

Rejection is explicit rather than silent. If `To` is not a known masking number,
or `From` is not the registered caller for that leg, `resolve()` returns `None`
and the backend answers with a spoken message plus
`<Hangup reason="rejected"/>`. Both failure modes produce the same message on
purpose, so a caller probing the number cannot tell which check failed.

---

## Architecture

| File | Responsibility |
|------|----------------|
| `app.py` | FastAPI application. `POST /answer` is the webhook Vobiz calls on every inbound call and logs each decision to stdout; `GET /health` is a liveness probe returning `{"status": "ok", "strategy": "two-way-client-hosted"}`. |
| `mappings.py` | The routing brain. Reads `FE`, `CUSTOMER`, `M1` and `M2` from the environment, builds a `masking number -> Leg` table, normalises numbers, and exposes `resolve(to_number, from_number)`. |
| `vobiz_xml.py` | Builders that emit Vobiz XML strings — `response()`, `dial()`, `speak()`, `hangup()`, `gather()` — with attribute quoting and text escaping handled via `xml.sax.saxutils`. |
| `setup_live.py` | One-time live provisioning. Creates a Vobiz Application pointing at `PUBLIC_BASE_URL/answer` and attaches it to both `M1` and `M2`. |
| `test_flows.py` | Offline tests driving the app through `fastapi.testclient.TestClient` — both directions plus the two rejection paths. No calls, no credentials, no network. |
| `.env.example` | Template for the seven environment variables the code reads. Copy to `.env`, which is gitignored. |
| `GUIDE.md` | A long, beginner-friendly walkthrough of the same flow, including wire-level message examples and a glossary. |

### The `Leg` model

`mappings.py` describes each direction with a small dataclass, which is what
makes the cross-mapped caller ID explicit rather than implied:

| Field | Meaning |
|-------|---------|
| `masking_number` | The number that was dialled — the `To` on the webhook. |
| `allowed_caller` | The single registered real number permitted to use this leg. |
| `destination` | The real number to bridge to. |
| `caller_id_shown` | The masking number the destination should see — the *other* mask. |

### Where state lives

| Concern | Owner |
|---------|-------|
| Phone numbers (DIDs) | Vobiz |
| `answer_url` routing (the Application object) | Vobiz |
| Mapping — number ↔ person ↔ caller ID | **Your backend** (`mappings.py`, loaded from `.env`) |
| Registered-caller check | **Your backend** |
| Call bridging and media | Vobiz |
| Per-call state | **None** — stateless request and response |

Because the backend keeps no state, `POST /answer` is safe to retry and safe to
run behind a load balancer with any number of replicas. The system's only durable
state is the mapping table, which today is a set of environment variables.

---

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| A Vobiz account | Sign up at [vobiz.ai](https://vobiz.ai). You need your Auth ID and Auth Token from the [console](https://console.vobiz.ai). |
| Two Vobiz DIDs | Voice-enabled numbers on your account, one per direction. |
| Two real phones | Both the agent number and the customer number ring for real when you test live, and both must be the numbers you registered. |
| Python 3.9 or newer | Every module uses `from __future__ import annotations`, so PEP 604 (`str \| None`) syntax is fine on 3.9. Developed against 3.11. |
| An HTTPS tunnel | [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) or [ngrok](https://ngrok.com/), so Vobiz can reach a locally running server. Vobiz needs a publicly resolvable HTTPS URL. |
| `curl` (optional) | For poking the webhook by hand. |

You do **not** need a database, a message queue, or any cloud account beyond
Vobiz to run this example.

---

## Setup

1. **Clone the repository and enter it.**

   ```bash
   git clone https://github.com/vobiz-ai/Vobiz-Two-Way-Number-Masking.git
   cd Vobiz-Two-Way-Number-Masking
   ```

2. **Create a virtual environment and install the dependencies.**

   ```bash
   python -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Install `httpx` if you intend to run the test suite.** `TestClient` needs
   it and it is not listed in `requirements.txt`.

   ```bash
   pip install httpx
   ```

4. **Create your `.env`.**

   ```bash
   cp .env.example .env
   ```

   Fill in `VOBIZ_AUTH_ID` and `VOBIZ_AUTH_TOKEN`, set `M1` and `M2` to your two
   DIDs, and set `FE` and `CUSTOMER` to the two real phones allowed to use them.
   Every variable is documented under [Configuration](#configuration).

5. **Confirm the routing logic before touching your live account.**

   ```bash
   pytest -q
   ```

6. **Start the server.**

   ```bash
   uvicorn app:app --reload --port 8001
   ```

7. **Expose it over HTTPS.** In a second terminal:

   ```bash
   cloudflared tunnel --url http://127.0.0.1:8001
   ```

   Copy the printed `https://….trycloudflare.com` URL into `.env` as
   `PUBLIC_BASE_URL`.

8. **Provision your live Vobiz account.** This creates an Application and
   attaches it to both DIDs, so run it deliberately:

   ```bash
   ./.venv/bin/python setup_live.py
   ```

9. **Place a real call in each direction.** Dial **M1** from the agent phone —
   the customer rings showing **M2**. Then dial **M2** from the customer phone —
   the agent rings showing **M1**.

> A `trycloudflare.com` hostname is ephemeral. If the tunnel restarts and the URL
> changes, update `PUBLIC_BASE_URL` and re-run `setup_live.py`, or point the
> Application at a stable domain you control.

---

## Configuration

Everything is read from the environment. `python-dotenv` loads a local `.env`
automatically at import time, and `.env` is gitignored. No phone number or
credential is hardcoded in source.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `VOBIZ_AUTH_ID` | Yes, for `setup_live.py` | none | Your Vobiz Auth ID, sent as the `X-Auth-ID` header and used in the account path of every REST call. `setup_live.py` reads it with `os.environ[...]` and raises `KeyError` if it is absent. Not read by `app.py`. |
| `VOBIZ_AUTH_TOKEN` | Yes, for `setup_live.py` | none | Your Vobiz Auth Token, sent as the `X-Auth-Token` header. Also mandatory in `setup_live.py`. Not read by `app.py`. |
| `VOBIZ_API_BASE` | No | `https://api.vobiz.ai/api/v1` | Base URL for the Vobiz REST API. Override only to target a different environment. |
| `PUBLIC_BASE_URL` | Yes, for `setup_live.py` | none | The public HTTPS origin of *this* backend. `setup_live.py` strips any trailing slash and registers `<PUBLIC_BASE_URL>/answer` as the Application's `answer_url` and `hangup_url`. Not read by `app.py`. |
| `M1` | Yes in practice | `919000000001` | The agent's masking DID, in E.164 without a leading `+`. The agent dials this to reach the customer; the customer is shown `M2`. `setup_live.py` attaches the Application to it. |
| `M2` | Yes in practice | `919000000002` | The customer's masking DID, in E.164 without a leading `+`. The customer dials this to reach the agent; the agent is shown `M1`. Also attached by `setup_live.py`. |
| `FE` | Yes in practice | `918888800001` | The field agent's real phone. This is the only number permitted to dial `M1`, and the number bridged to when someone dials `M2`. |
| `CUSTOMER` | Yes in practice | `918888800002` | The customer's real phone. This is the only number permitted to dial `M2`, and the number bridged to when someone dials `M1`. |
| `APP_NAME` | No | `vobiz_two_way_number_masking` | Name given to the Vobiz Application created by `setup_live.py`. Useful when you provision more than one environment against the same account. |

Notes on the defaults: the placeholder values let `uvicorn` start and `pytest`
pass with no `.env` at all, which is what makes the offline test loop possible.
They are not routable numbers — replace them before going live. Note also that
`setup_live.py` reads `M1` and `M2` with `os.environ.get` and skips whichever is
absent, so a typo in a variable name silently attaches fewer numbers than you
expect; check the `ATTACH` lines it prints.

---

## Running it

Start the webhook server:

```bash
uvicorn app:app --reload --port 8001
```

You should see uvicorn bind to `127.0.0.1:8001`. Confirm it is alive:

```bash
curl -s localhost:8001/health
# {"status":"ok","strategy":"two-way-client-hosted"}
```

Simulate exactly what Vobiz POSTs when the agent dials M1:

```bash
curl -s -X POST localhost:8001/answer -d "From=918888800001" -d "To=919000000001"
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response><Dial callerId="919000000002" timeout="30"><Number>918888800002</Number></Dial></Response>
```

Note the cross-mapping: the customer is dialled and shown **M2**, not M1. Now the
other direction, and then a caller who is not registered:

```bash
curl -s -X POST localhost:8001/answer -d "From=918888800002" -d "To=919000000002"
# -> <Dial callerId="919000000001"><Number>918888800001</Number></Dial>

curl -s -X POST localhost:8001/answer -d "From=910000000000" -d "To=919000000001"
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response><Speak>Sorry, this number is not authorised for your account.</Speak><Hangup reason="rejected"/></Response>
```

The server logs each decision to stdout, which is the fastest way to see what it
did:

```
[ANSWER] From='918888800001' To='919000000001' Direction='' CallStatus='' CallUUID=''
[ANSWER] BRIDGE: dial 918888800002 showing callerId 919000000002
[ANSWER] REJECTED: no mapping for To='919000000001' from From='910000000000'
```

Run the offline suite, which covers both directions, an unregistered caller and
an unknown masking number:

```bash
pytest -q
# 4 passed
```

When you run `setup_live.py`, expect a `201` from the create call, an `app_id`,
then one attach line per masking number:

```
[*] Creating application 'vobiz_two_way_number_masking' -> answer_url=https://….trycloudflare.com/answer
    CREATE -> 201 {"app_id": …}
[*] app_id = …
    ATTACH 919000000001 -> 200 …
    ATTACH 919000000002 -> 200 …
```

---

## Reference

### HTTP surface of this backend

| Method | Path | Called by | Input | Response |
|--------|------|-----------|-------|----------|
| `POST` | `/answer` | Vobiz, on every inbound call to an attached DID | Form fields `From`, `To` (both required), plus optional `CallUUID`, `Direction`, `CallStatus` | `application/xml` — a `<Response>` containing either `<Dial>` or `<Speak>` + `<Hangup>` |
| `GET` | `/health` | You, or your monitoring | none | `{"status": "ok", "strategy": "two-way-client-hosted"}` |

`From` and `To` are declared with `Form(...)`, so a request missing either one
gets a `422` from FastAPI rather than reaching the handler.

### Vobiz XML elements used

| Element | Attributes used here | Purpose |
|---------|----------------------|---------|
| [`<Response>`](https://docs.vobiz.ai/xml/overview/how-it-works) | — | Root element of every reply. |
| [`<Dial>`](https://docs.vobiz.ai/xml/dial) | `callerId`, `timeout` | Places the B-leg and bridges it to the A-leg. `callerId` is set to the *opposite* masking number, which is what produces the cross-mapped identity. `timeout` is 30 seconds. |
| `<Number>` | — | Nested inside `<Dial>`; the real destination to ring. |
| [`<Speak>`](https://docs.vobiz.ai/xml/speak) | — | Reads the rejection message to the caller. |
| [`<Hangup>`](https://docs.vobiz.ai/xml/hangup) | `reason` | Ends the call. This example uses `reason="rejected"`. |

`vobiz_xml.py` also ships a [`<Gather>`](https://docs.vobiz.ai/xml/gather)
builder supporting `action`, `method`, `inputType`, `numDigits`, `finishOnKey`,
`executionTimeout` and `language`. This flavour does not use it — it is there
because the four masking examples share the same helper module.

### Vobiz REST calls made by `setup_live.py`

Both requests carry the headers `X-Auth-ID`, `X-Auth-Token` and
`Content-Type: application/json`, with a 20-second timeout.

| Call | Request | Body |
|------|---------|------|
| [Create Application](https://docs.vobiz.ai/applications) | `POST {VOBIZ_API_BASE}/Account/{auth_id}/Application/` | `app_name`, `answer_url`, `answer_method: POST`, `hangup_url`, `hangup_method: POST` |
| [Attach number](https://docs.vobiz.ai/applications) | `POST {VOBIZ_API_BASE}/Account/{auth_id}/numbers/{%2BDID}/application` | `{"application_id": …}` |

The DID in the attach path is URL-encoded with its `+` prefix — `919000000001`
becomes `%2B919000000001`.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Caller hears "Sorry, this number is not authorised for your account." | `resolve()` returned `None`. Either `To` is not `M1` or `M2`, or `From` is not the registered caller for that leg. The message is identical for both cases by design. | Read the `[ANSWER] REJECTED` line in the server log — it prints both values — then correct `FE`/`CUSTOMER` or `M1`/`M2` and restart, since the table is built once at import time. |
| The agent dials M1 and it is rejected, even though `FE` looks right. | The two legs are asymmetric: `M1` accepts only `FE`, and `M2` accepts only `CUSTOMER`. Swapping the two masking numbers in `.env` inverts the whole table. | Confirm `M1` is the number the *agent* dials and `M2` the number the *customer* dials. |
| `pytest` aborts with `RuntimeError: The starlette.testclient module requires the httpx package to be installed.` | `requirements.txt` does not list `httpx`, which `fastapi.testclient.TestClient` needs. | `pip install httpx`, then re-run `pytest -q`. |
| `POST /answer` returns `422 Unprocessable Entity`. | `From` or `To` was absent from the form body, or `python-multipart` is not installed so FastAPI cannot parse `application/x-www-form-urlencoded`. | Send both fields, and confirm `pip install -r requirements.txt` completed — `python-multipart` is pinned there. |
| `setup_live.py` exits immediately with `KeyError: 'VOBIZ_AUTH_ID'`. | `load_dotenv()` reads `.env` relative to the working directory and found nothing, or the variable is missing from the file. | Run the script from the repository root and confirm `.env` exists with all three mandatory variables. |
| `setup_live.py` prints only one `ATTACH` line. | `NUMBERS` is built from `os.environ.get("M1")` and `os.environ.get("M2")`, and silently drops whichever is unset — usually a typo in the variable name. | Check both `M1` and `M2` are present in `.env` and spelled exactly. |
| `CREATE -> 401` (or any non-`200`/`201`) and the script stops with exit code 1. | Wrong Auth ID or Auth Token, or `VOBIZ_API_BASE` points somewhere unexpected. | Re-copy both credentials from the console; leave `VOBIZ_API_BASE` at its default unless you were told otherwise. |
| `ATTACH … -> 404`. | The number is not on your account, or it was written with a `+`, spaces, or no country code — `setup_live.py` prepends the `+` itself. | Use bare E.164 digits with country code and no `+` for `M1` and `M2`, and confirm both DIDs are listed on your account. |
| Vobiz reports the answer URL is unreachable, or calls simply hang up. | The tunnel restarted and issued a new hostname, so the Application's `answer_url` points at a dead origin. | Update `PUBLIC_BASE_URL` and re-run `setup_live.py`, or move to a stable HTTPS domain. |
| A call from a phone with an unusual dial format is accepted and you expected a rejection. | `_norm()` compares only the **last ten digits**, so country code and formatting differences are absorbed by design. | Nothing to fix. If you need exact matching, tighten `_norm()` in `mappings.py`. |

---

## Security notes

- **The mapping is the sensitive asset.** `FE` and `CUSTOMER` are real personal
  phone numbers, and the table also encodes the *relationship* between them,
  which is often more sensitive than either number alone. Keep these values in a
  secret manager rather than a checked-in file or a container image layer, and
  keep `.env` gitignored — it already is.
- **If the mapping leaks, masking stops protecting the pair.** An attacker who
  reads it learns both real numbers *and* that those two people are connected.
  Treat it as a personal-data breach: retire both masking DIDs, issue new ones,
  re-point the table, and notify the people involved under whatever regime
  applies to you.
- **`/answer` is unauthenticated in this example.** Anyone who discovers the
  tunnel URL can POST to it and, by varying `From`, probe which real numbers are
  registered against a masking DID. Before running this anywhere real, restrict
  the endpoint — an IP allow-list for Vobiz's egress, a shared secret in the
  path, mutual TLS, or a signature check — and serve it over HTTPS only.
- **Caller ID is an identity claim, not proof.** The registered-caller check
  trusts the `From` value Vobiz reports. That is a reasonable trust boundary on a
  carrier-delivered call, but it is not authentication in the cryptographic
  sense; for higher assurance, combine it with a PIN or an app-initiated session.
- **This example logs personal data to stdout.** `app.py` prints `From`, `To`,
  the resolved destination and the `CallUUID` on every call. That is deliberate
  for a sample you are debugging, and unsuitable as-is for anything real: those
  lines will be shipped to your log aggregator and retained. Redact or hash the
  numbers, keep `CallUUID` for correlation, and set a retention window.
- **Real numbers travel in the XML response.** The `<Dial>` body carries the
  destination in the clear, so the tunnel or load balancer terminating TLS is
  inside your trust boundary. Do not proxy the webhook through a third party you
  would not trust with the mapping table itself.
- **Credentials in `setup_live.py` are account-wide.** The Auth Token can create
  Applications and re-point numbers. Scope, store and rotate it accordingly, and
  never paste live values into an issue or a pull request.

---

## Roadmap

> Planned improvements to this example. Ideas and pull requests are welcome —
> open an issue to discuss anything here.

- [ ] Move the mapping out of environment variables into a datastore, so the
      example can serve many agent ↔ customer pairs at once instead of the single
      hardcoded pairing, without a process restart.
- [ ] Add an authenticated admin API and CLI for creating, editing and revoking
      pairings at runtime.
- [ ] Track DID inventory: record which pair each masking number is allocated to,
      release numbers when a pairing ends, and prevent a DID being reused while
      still live.
- [ ] Authenticate the inbound webhook so `/answer` accepts requests only from
      Vobiz, and add per-number rate limiting so a rejected caller cannot probe
      the registered-caller check indefinitely.
- [ ] Replace the stdout `print` calls with structured logging that redacts phone
      numbers by default, and emit metrics — masked-call volume per DID, bridge
      success rate, rejection counts — behind a `/metrics` endpoint.
- [ ] Broaden `test_flows.py` beyond the four existing cases to cover
      normalisation edge cases, missing configuration and malformed input, and
      run it in CI on every push.
- [ ] Pin the test dependencies (`httpx`) in `requirements.txt` so a fresh clone
      can run `pytest` without an extra install step.

---

## Contributing

Issues and pull requests are welcome — bug reports, corrections to the docs, and
additional test coverage all help.

Before opening a pull request:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt httpx
pytest -q
```

Please keep changes grounded in the Vobiz XML and REST behaviour documented at
[docs.vobiz.ai](https://docs.vobiz.ai), keep real phone numbers and credentials
out of commits, and describe how you verified a change — offline tests, a live
call, or both.

## License

Released under the [MIT License](./LICENSE) © Vobiz.

MIT is permissive: you may use, modify, and redistribute this code, including in
closed-source commercial products, provided the copyright notice and licence text
are retained. There is no warranty. If your organisation needs a different
licensing arrangement, contact [piyush@vobiz.ai](mailto:piyush@vobiz.ai).

## Built by Team Vobiz

[Vobiz](https://vobiz.ai) is a programmable voice and SIP-trunking platform for
voice APIs, SIP trunking, and AI voice agents. This repository is built and
maintained by the Vobiz team.

**Maintainer:** Piyush Sahoo — [piyush@vobiz.ai](mailto:piyush@vobiz.ai) · [LinkedIn](https://www.linkedin.com/in/piyush-s713/)

Questions, or want to talk through an integration? Open an issue on this repo,
or reach out directly at [piyush@vobiz.ai](mailto:piyush@vobiz.ai).

**Useful links:** [Docs](https://docs.vobiz.ai) · [API reference](https://docs.vobiz.ai/api-reference) · [Sign up](https://vobiz.ai)
