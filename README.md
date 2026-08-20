# Vobiz — Two-Way Number Masking

**Connect a field agent and a customer over a real phone call without ever
exposing either person's phone number — using two [Vobiz](https://vobiz.ai)
masking numbers and a tiny FastAPI backend.**

When either party dials a masking number, Vobiz calls your `answer_url` webhook;
your backend looks up the mapping and returns Vobiz XML that bridges the two
calls, presenting a masking number as the caller ID on each leg. The mapping
lives entirely on your side, so you keep full control and all the data.

> Built and maintained by **Team Vobiz**. This is the "two-way mapping, hosted by
> the client" flavour of Vobiz number masking — verified end-to-end on live
> Vobiz numbers.

---

## Why two-way masking

- The **agent** can call the **customer**, and the **customer** can call the
  **agent** — both directions work.
- Neither sees the other's real number; each only ever sees a Vobiz masking
  number.
- Each party gets **one consistent masking number** for the other (cross-mapped
  caller ID — explained below).

---

## How it works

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

---

## Configuration (everything via `.env`)

No phone numbers are hardcoded — `mappings.py` reads them from the environment.

```bash
cp .env.example .env
```

```ini
# Vobiz API credentials
VOBIZ_AUTH_ID=MA_XXXXXXXXXXXXXXXX
VOBIZ_AUTH_TOKEN=your_auth_token
VOBIZ_API_BASE=https://api.vobiz.ai/api/v1

# Public HTTPS URL of this backend (ngrok / cloudflared)
PUBLIC_BASE_URL=https://your-tunnel.trycloudflare.com

# Your two masking DIDs (E.164, no '+')
M1=919000000001      # agent's masking number
M2=919000000002      # customer's masking number

# Registered real phones allowed to use them (E.164)
FE=918888800001      # field agent
CUSTOMER=918888800002 # customer
```

`.env` is gitignored. Sensible placeholder defaults are baked in so the app and
tests run out-of-the-box without a `.env`.

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                 # fill in your values
uvicorn app:app --reload --port 8001
```

### Test offline (no real calls)

```bash
pytest -q
# or simulate exactly what Vobiz POSTs:
curl -s -X POST localhost:8001/answer -d "From=918888800001" -d "To=919000000001"
# -> <Dial callerId="919000000002"><Number>918888800002</Number></Dial>
```

Matching is tolerant of `+`, spaces, leading `0`, and a missing country code (it
compares the **last 10 digits**), so a call from `8888800001` matches a stored
`918888800001`.

### Go live

```bash
# 1. start the server
uvicorn app:app --port 8001

# 2. expose it over HTTPS (no signup needed)
cloudflared tunnel --url http://127.0.0.1:8001
#    -> put the https://...trycloudflare.com URL into .env as PUBLIC_BASE_URL

# 3. create the Vobiz Application + attach it to M1 and M2 (run this yourself)
./.venv/bin/python setup_live.py
```

`setup_live.py` calls two Vobiz APIs:
1. **Create Application** — `POST /Account/{auth_id}/Application/` with
   `answer_url = <PUBLIC_BASE_URL>/answer`.
2. **Attach to number** — `POST /Account/{auth_id}/numbers/%2B<DID>/application`
   for both `M1` and `M2`.

Then call **M1** from the agent phone → the customer rings showing **M2**.

> A `trycloudflare.com` URL is temporary; if it changes, update `PUBLIC_BASE_URL`
> and re-run `setup_live.py`. Use a stable HTTPS domain in production.

---

## Project structure

| File | Purpose |
|------|---------|
| `app.py` | FastAPI server: `/answer` (the webhook Vobiz calls) and `/health`. |
| `mappings.py` | Loads numbers from `.env`; the lookup table + format-tolerant matching (`_norm`). |
| `vobiz_xml.py` | Helpers that build Vobiz XML (`<Response>`, `<Dial>`, `<Speak>`, `<Hangup>`). |
| `setup_live.py` | One-time: create a Vobiz Application and attach it to your DIDs. |
| `test_flows.py` | Offline tests of the returned XML (valid + invalid cases). |
| `GUIDE.md` | A long, beginner-friendly explanation of every concept. |

---

## Architecture

- **Vobiz** owns the masking numbers, terminates the PSTN/SIP call, and performs
  the actual bridging. It is stateless about *who maps to whom* — it asks your
  backend on every call.
- **Application** is the Vobiz object holding your `answer_url`; numbers are
  *attached* to it so inbound calls trigger the webhook.
- **Your backend** owns all logic and data: the mapping, the registered-caller
  check, and the `<Dial>`/caller-ID decision. It keeps **no call state** — each
  request is independent and idempotent, so Vobiz can safely retry (up to 3×).

| Concern | Owner |
|---------|-------|
| Phone numbers (DIDs) | Vobiz |
| answer_url / webhook routing | Vobiz Application |
| Mapping (number ↔ person ↔ caller ID) | **Your backend** (`mappings.py`) |
| Call bridging / media | Vobiz |
| Per-call state | None (stateless request/response) |

For production: move the mapping into a database, verify requests really come
from Vobiz, use a stable HTTPS domain, and log every `CallUUID` for audit.

---

## Two numbers vs. one number

This uses **two** masking numbers, one per direction, so the dialled number *is*
the direction — an unambiguous, one-line lookup, and a consistent identity per
party. You *can* mask with a single number, but then the number alone cannot tell
the direction, so you must disambiguate another way:

| Approach | How it resolves direction | Catch |
|----------|---------------------------|-------|
| **Two numbers (this repo)** | The dialled number = the direction | Costs 2 DIDs; registered numbers only |
| **One number + caller check** | By *who* is calling (`From`) | One pair at a time; fails for unknown caller IDs |
| **One number + PIN/IVR** | Caller types a PIN that selects the destination | Adds a PIN step + rotation; but scales on a single DID |
| **Number pool + sessions** | A temporary session per delivery, recycled | Needs session bookkeeping |

**Pros of this strategy**
- Tight, explicit control over who may call whom.
- You own and keep all mapping data.
- Clean, consistent caller identity; no PIN friction.
- Stateless, idempotent webhook — easy to scale and safe under retries.

**Cons**
- Needs **two** DIDs per pairing pattern (more cost than a single-number setup).
- **Registered numbers only** — callers must use known phones.
- You host the lookup service (fast, online, HTTPS).

---

## Built by Team Vobiz

[Vobiz](https://vobiz.ai) is a programmable voice & SIP-trunking platform. This
reference implementation is maintained by the Vobiz team.

**Maintainer:** Piyush Sahoo — [piyush@vobiz.ai](mailto:piyush@vobiz.ai) · [LinkedIn](https://www.linkedin.com/in/piyush-s713/)

Questions, or want to talk through an integration? Open an issue on this repo, or reach out directly at [piyush@vobiz.ai](mailto:piyush@vobiz.ai).

**Useful links:** [Docs](https://docs.vobiz.ai) · [API reference](https://docs.vobiz.ai/api-reference) · [Sign up](https://vobiz.ai)

## License

[MIT](./LICENSE) © Vobiz
