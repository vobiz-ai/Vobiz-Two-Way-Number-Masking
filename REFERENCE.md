# Reference: Two-way number masking with FastAPI on Vobiz

The details behind this example. To set it up and run it, start with the [README](./README.md).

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

This flavour uses **two** masking numbers, one per direction, so the dialed
number *is* the direction — an unambiguous one-line lookup and a consistent
identity for each party. Masking on a single number is possible, but then the
number alone cannot express direction, so it has to be disambiguated another way:

| Approach | How it resolves direction | Catch |
|----------|---------------------------|-------|
| **Two numbers (this repo)** | The dialed number = the direction | Costs two DIDs; registered numbers only |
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

## How it works

A call has two legs. The **A-leg** is the inbound call from whoever dialed the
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
spaces or a leading zero are absorbed. Mapping keys are pre-normalized at import
time, so lookups cost nothing at call time.

Rejection is explicit rather than silent. If `To` is not a known masking number,
or `From` is not the registered caller for that leg, `resolve()` returns `None`
and the backend answers with a spoken message plus
`<Hangup reason="rejected"/>`. Both failure modes produce the same message on
purpose, so a caller probing the number cannot tell which check failed.

## Architecture

| File | Responsibility |
|------|----------------|
| `app.py` | FastAPI application. `POST /answer` is the webhook Vobiz calls on every inbound call and logs each decision to stdout; `GET /health` is a liveness probe returning `{"status": "ok", "strategy": "two-way-client-hosted"}`. |
| `mappings.py` | The routing brain. Reads `FE`, `CUSTOMER`, `M1` and `M2` from the environment, builds a `masking number -> Leg` table, normalizes numbers, and exposes `resolve(to_number, from_number)`. |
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
| `masking_number` | The number that was dialed — the `To` on the webhook. |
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
<Response><Speak>Sorry, this number is not authorized for your account.</Speak><Hangup reason="rejected"/></Response>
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
| [`<Response>`](https://www.vobiz.ai/docs/xml/overview/how-it-works) | — | Root element of every reply. |
| [`<Dial>`](https://www.vobiz.ai/docs/xml/dial) | `callerId`, `timeout` | Places the B-leg and bridges it to the A-leg. `callerId` is set to the *opposite* masking number, which is what produces the cross-mapped identity. `timeout` is 30 seconds. |
| `<Number>` | — | Nested inside `<Dial>`; the real destination to ring. |
| [`<Speak>`](https://www.vobiz.ai/docs/xml/speak) | — | Reads the rejection message to the caller. |
| [`<Hangup>`](https://www.vobiz.ai/docs/xml/hangup) | `reason` | Ends the call. This example uses `reason="rejected"`. |

`vobiz_xml.py` also ships a [`<Gather>`](https://www.vobiz.ai/docs/xml/gather)
builder supporting `action`, `method`, `inputType`, `numDigits`, `finishOnKey`,
`executionTimeout` and `language`. This flavour does not use it — it is there
because the four masking examples share the same helper module.

### Vobiz REST calls made by `setup_live.py`

Both requests carry the headers `X-Auth-ID`, `X-Auth-Token` and
`Content-Type: application/json`, with a 20-second timeout.

| Call | Request | Body |
|------|---------|------|
| [Create Application](https://www.vobiz.ai/docs/applications) | `POST {VOBIZ_API_BASE}/Account/{auth_id}/Application/` | `app_name`, `answer_url`, `answer_method: POST`, `hangup_url`, `hangup_method: POST` |
| [Attach number](https://www.vobiz.ai/docs/applications) | `POST {VOBIZ_API_BASE}/Account/{auth_id}/numbers/{%2BDID}/application` | `{"application_id": …}` |

The DID in the attach path is URL-encoded with its `+` prefix — `919000000001`
becomes `%2B919000000001`.

