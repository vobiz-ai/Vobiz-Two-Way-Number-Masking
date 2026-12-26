# Two-way number masking with FastAPI on Vobiz

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![Vobiz docs](https://img.shields.io/badge/Vobiz-docs-E83C00.svg)](https://www.vobiz.ai/docs/examples/vobiz-two-way-number-masking-python)

Connect a field agent and a customer through two masking numbers so neither ever sees the other's real number: either side can call, and both directions stay private.

> [!NOTE]
> New to the concept? Read [What Is Number Masking? A Call Masking Guide for India](https://www.vobiz.ai/docs/blogs/what-is-number-masking) for the why and the call-flow theory, then come back here to build it.

**Built with:** Python, VobizXML `<Dial callerId>`, `<Number>`, `<Speak>` and `<Hangup>`, FastAPI

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/how-it-works-dark.svg">
  <img src="./assets/how-it-works-light.svg" alt="The agent dials masking number M1, Vobiz asks your server where to send the call, and Vobiz dials the customer showing M2 as the caller ID.">
</picture>

1. The agent dials masking number M1.
2. The phone network delivers the call to Vobiz.
3. Vobiz posts the call to `/answer` with From (the agent) and To (M1).
4. Your server checks that the agent is allowed to use M1 and returns `<Dial callerId="M2">` to the customer's real number.
5. Vobiz rings the customer, who sees M2. A call from the customer to M2 works the same way in reverse, and the agent sees M1.
6. The phone network rings the phone.

Caller IDs are **cross-mapped**, so each party always sees one consistent number for the other:

| Dialed number (`To`) | Allowed caller (`From`) | Bridges to | Caller ID shown |
|---|---|---|---|
| `M1` | the agent | the customer | `M2` |
| `M2` | the customer | the agent | `M1` |

Matching uses the last 10 digits, so `+`, spaces, a leading `0` or a missing country code still match. A caller who isn't registered for that masking number hears a rejection instead.

## Before you start

- Python 3.9 or newer.
- Your Vobiz Auth ID and Auth Token.
- Two Vobiz numbers to use as masking numbers.
- A public HTTPS tunnel, such as `cloudflared` or [ngrok](https://ngrok.com).

## Run it

### 1. Clone the repo and install

```bash
git clone https://github.com/vobiz-ai/Vobiz-Two-Way-Number-Masking.git
cd Vobiz-Two-Way-Number-Masking
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Fill in `.env` with the variables under [Configuration](#configuration). All numbers come from the environment, so none live in the code.

### 3. Start the server

```bash
uvicorn app:app --reload --port 8001
```

### 4. Expose it over HTTPS

```bash
cloudflared tunnel --url http://127.0.0.1:8001
```

Or use `ngrok http 8001`. Copy the `https://` URL it prints into `PUBLIC_BASE_URL`.

### 5. Go live

```bash
python setup_live.py
```

This [creates a Vobiz application](https://www.vobiz.ai/docs/applications/create-application) whose Answer URL is `PUBLIC_BASE_URL/answer`, then [attaches](https://www.vobiz.ai/docs/applications/attach-number) **both** masking numbers to it. You can also do this in the console: create one application and attach both numbers.

### 6. Test it

Without a real call, simulate Vobiz's webhook:

```bash
curl -X POST localhost:8001/answer -d "From=91XXXXXXXXXX" -d "To=91YYYYYYYYYY"
```

With `From` set to `FE` and `To` set to `M1`, the response dials the customer and shows `M2` as the caller ID. An unregistered caller gets `<Speak>Sorry, this number is not authorised…</Speak>` and `<Hangup reason="rejected"/>`. Then place a real call: from the agent's phone, dial `M1`, and the customer's phone rings showing `M2`.

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `VOBIZ_AUTH_ID` | Yes | None | Your Vobiz Auth ID, sent as `X-Auth-ID` to place calls. |
| `VOBIZ_AUTH_TOKEN` | Yes | None | Your Vobiz Auth Token, sent as `X-Auth-Token`. Keep it out of version control. |
| `VOBIZ_API_BASE` | No | `https://api.vobiz.ai/api/v1` | API base URL. |
| `PUBLIC_BASE_URL` | Yes | None | Your public HTTPS tunnel. `setup_live.py` uses it to build the Answer URL. |
| `M1` | Yes | A placeholder | Masking number the **agent** dials to reach the customer. |
| `M2` | Yes | A placeholder | Masking number the **customer** dials to reach the agent. |
| `FE` | Yes | A placeholder | The field agent's real number. |
| `CUSTOMER` | Yes | A placeholder | The customer's real number. |
| `APP_NAME` | No | `vobiz_two_way_number_masking` | Name of the application `setup_live.py` creates. |

## Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/answer` | The **Answer URL**. Finds the mapping for the dialed number and returns `<Dial>`, or a rejection. |
| GET | `/health` | Health check. |

## Key code

The `/answer` handler is stateless, so retries are safe and you can run many copies behind a load balancer:

```python
@app.post("/answer")
async def answer(From: str = Form(...), To: str = Form(...)) -> Response:
    leg = mappings.resolve(to_number=To, from_number=From)
    if leg is None:
        xml = response(
            speak("Sorry, this number is not authorised for your account."),
            hangup(reason="rejected"),
        )
        return Response(content=xml, media_type="application/xml")
    # callerId is always the masking number, never the real caller
    xml = response(dial(leg.destination, caller_id=leg.caller_id_shown, timeout=30))
    return Response(content=xml, media_type="application/xml")
```

## Troubleshooting

| Problem | Likely cause | Fix |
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

## Before you go to production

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

## Learn more

- [Docs page for this example](https://www.vobiz.ai/docs/examples/vobiz-two-way-number-masking-python)
- [Reference](./REFERENCE.md): the full call flow, file layout, endpoints and customization notes
- [Number Masking API: Hide Real Numbers for Marketplaces](https://www.vobiz.ai/docs/solutions/number-masking): where two-way masking fits: ride-hailing, delivery and marketplaces.
- [Validate callbacks: verify Vobiz signatures](https://www.vobiz.ai/docs/concepts/validating-callbacks): verify webhook requests before acting on them.
- [Dial XML element: connect the call to others](https://www.vobiz.ai/docs/xml/dial): every `<Dial>` attribute.

## Support

- **A problem with this example:** [open an issue](https://github.com/vobiz-ai/Vobiz-Two-Way-Number-Masking/issues).
- **Your account, your numbers or a live call:** in the [Vobiz Console](https://console.vobiz.ai), click **Support** > **Submit a Ticket**. Include the call UUID and the time of the call. Never share your Auth Token.
- **Platform status:** [status.vobiz.ai](https://status.vobiz.ai)

## License

[MIT](./LICENSE) © Vobiz

**Maintainer:** Piyush Sahoo · [LinkedIn](https://www.linkedin.com/in/piyush-s713/)
