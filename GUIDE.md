# Strategy 1 — Two-Way Masking (Hosted by You): The Complete Beginner Guide

> Read this even if you have never built a phone system before. We explain every
> single word, every number, and every step. Nothing is assumed.

---

## Table of contents

1. [What is "number masking" in plain words](#1-what-is-number-masking-in-plain-words)
2. [The cast of characters (the people and the phones)](#2-the-cast-of-characters)
3. [What "two-way, hosted by you" actually means](#3-what-two-way-hosted-by-you-means)
4. [How many phone numbers do you need? (very important)](#4-how-many-phone-numbers-do-you-need)
5. [The exact numbers we use in this example](#5-the-exact-numbers-we-use-in-this-example)
6. [The end-to-end story, told like a bedtime story](#6-the-end-to-end-story)
7. [The same story again, but with the technical names](#7-the-same-story-with-technical-names)
8. [Pictures (ASCII diagrams) of both directions](#8-pictures-of-both-directions)
9. [The exact messages that travel on the wire](#9-the-exact-messages-on-the-wire)
10. [The code, line by line](#10-the-code-line-by-line)
11. [How to run it on your computer](#11-how-to-run-it-on-your-computer)
12. [How to connect it to your REAL Vobiz number](#12-connect-it-to-your-real-vobiz-number)
13. [How to test it without making real calls](#13-test-without-real-calls)
14. [What can go wrong and how to fix it](#14-what-can-go-wrong)
15. [Pros, cons, and when to choose this](#15-pros-cons-and-when-to-choose-this)
16. [Frequently asked questions](#16-frequently-asked-questions)
17. [Glossary — every term explained](#17-glossary)

---

## 1. What is "number masking" in plain words

Imagine two people need to talk on the phone, but **neither of them should see the
other person's real phone number**.

- A **delivery agent** needs to call a **customer** to ask "where is your gate?"
- But the company does not want the agent to keep the customer's personal number.
- And the company does not want the customer to see the agent's personal number.

So instead of the two real numbers talking directly, both of them talk to a
**third number in the middle**. That middle number is owned by Vobiz. It is like
a **telephone receptionist** who connects two people but never tells either of
them the other's real number.

That middle number is called the **masking number** (because it "masks", or
hides, the real numbers, the way a mask hides a face).

**The golden rule of masking:** the two real people never dial each other. They
both dial the masking number. The system in the middle figures out who they
*really* want to reach, and connects the two calls together. This "connecting two
calls into one conversation" is called **bridging**.

That's it. That's the whole idea. Everything else in this guide is just *how* we
make that happen with Vobiz and Python.

---

## 2. The cast of characters

Throughout this guide we use the same five "actors". Memorise these — every other
section refers back to them.

| Short name | Who they are | Real phone number (example) | Do they see real numbers? |
|------------|--------------|------------------------------|----------------------------|
| **FE** | Field Executive / delivery **agent** | `+91 98765 11111` | No |
| **Customer** | The person receiving the delivery | `+91 98765 22222` | No |
| **Vobiz** | The phone platform / receptionist in the middle | (the cloud) | — |
| **M1** | Masking number used **when the agent calls the customer** | `+91 80 4000 1234` | shown to the customer |
| **M2** | Masking number used **when the customer calls the agent** | `+91 80 5000 9876` | shown to the agent |

> ⚠️ **You need two Vobiz numbers for this strategy** — one masking number per
> direction (M1 and M2). All numbers are configured in `.env` (see the README);
> nothing is hardcoded. If you only have a single number, a PIN-based single-DID
> approach is the alternative (see the "Two numbers vs. one number" section of the
> README).

A note on the word **"hosted by you"**: it means *your* computer/server keeps the
table of "which masking number maps to which real person". Vobiz does not store
that table. Vobiz just asks your server "hey, someone dialled M1, what do I do?"
and your server answers. You are the boss of the mapping. That is why this is
called "hosted by client" (client = you).

---

## 3. What "two-way, hosted by you" actually means

Let's break the name into three pieces, because the name tells you everything.

**"Two-way"** means the connection works in *both directions*:
- The agent can start a call to the customer. ✅
- The customer can start a call to the agent. ✅

Some masking setups only work one way (only the agent can start). This one works
both ways. To make both ways work, we use **two** masking numbers — one for each
direction. (We'll see exactly why in section 4.)

**"Hosted by you"** means your server owns the lookup table. When a call comes in,
Vobiz phones your server and asks "what should I do with this call?" Your server
looks in its own table and replies. You keep full control and full data.

**"Mapping"** is just a fancy word for a **lookup table** — a list that says
"this masking number belongs to this pair of people". Like a contacts list, but
for masking.

---

## 4. How many phone numbers do you need?

This is the question everyone gets wrong, so we go slowly.

A masking number is **one-directional in meaning**. When the agent dials M1, the
system needs to know "M1 means: connect the agent to the customer". When the
customer dials a number to reach the agent, the system needs a *different* clue,
because the customer is a *different person* dialling.

Could we use the *same* number for both? Let's try and watch it break:

- Suppose both agent and customer dial the same number `M`.
- The agent dials `M`. The system thinks: "someone dialled M, connect them to...
  the customer." ✅ Works.
- The customer dials `M`. The system thinks: "someone dialled M, connect them
  to... the customer." ❌ **Wrong!** The customer wanted the agent, but the rule
  for `M` says "connect to customer". The customer would get connected to
  themselves, or to nobody.

So with a single shared number, the system cannot tell the two directions apart
**unless** it also checks *who is calling*. This strategy keeps things simple and
safe by using **two separate numbers**, one per direction:

- **M1** = "the agent is calling → connect to the customer"
- **M2** = "the customer is calling → connect to the agent"

**Therefore: this strategy needs 2 masking numbers (DIDs) per agent↔customer
relationship pattern.**

> "DID" just means a real phone number you rent. It stands for *Direct Inward
> Dialing*. Every time you read "DID", read "a phone number you own".

> Could you reuse M1/M2 across many agent-customer pairs? Yes, if your lookup
> also keys on the caller's real number. The sample code below keys purely on the
> masking number for clarity, so in the simplest form it is 2 numbers per pair.
> In a real fleet you would key on (masking number + caller) and reuse the two
> numbers for everyone. We keep the simple version here so a beginner can follow.

---

## 5. The exact numbers we use in this example

Copy this little table to a sticky note; we use it everywhere below.

```
Agent (FE) real number ........ +91 98765 11111   (in code: 919876511111)
Customer real number .......... +91 98765 22222   (in code: 919876522222)
M1 (agent → customer) ......... +91 80 4000 1234  (in code: 918040001234)
M2 (customer → agent) ......... +91 80 5000 9876  (in code: 918050009876)
```

Why do we drop the `+` and the spaces in the code? Because phone systems like
numbers in a clean format called **E.164**: country code + number, digits only,
no symbols. `+91 98765 11111` becomes `919876511111`. Same number, just tidy.

---

## 6. The end-to-end story

Let's tell the whole thing as a simple story, twice — first the agent calls, then
the customer calls.

### Story A — the agent (FE) calls the customer

1. The agent opens the delivery app on their phone. The app shows a green
   **Call** button. The agent does **not** see the customer's real number. The
   app already knows that to reach this customer, it should dial **M1**.
2. The agent taps **Call**. Their phone dials **M1** (`+91 80 4000 1234`).
3. The call travels to **Vobiz**, because Vobiz owns M1.
4. Vobiz thinks: "Someone is calling M1. I don't know what to do — let me ask the
   owner's server." Vobiz sends a little web message (an HTTP request) to **your
   server**. This message includes: *who is calling* (the agent's number) and
   *what number they dialled* (M1).
5. **Your server** looks in its table: "M1 → connect to the customer
   `919876522222`, and show M1 as the caller ID." It replies to Vobiz with a tiny
   instruction sheet written in **XML** (a simple text format). The instruction
   says: *"Dial the customer, and pretend the call is coming from M1."*
6. Vobiz reads the instruction and places a **second** call — from M1 to the
   customer's real number.
7. The customer's phone rings. The customer sees the call is coming from **M1**,
   not from the agent's real number. The customer answers.
8. Vobiz now **bridges** (joins) the two calls: agent↔M1 and M1↔customer become
   one conversation. They talk. Neither saw the other's real number. 🎉

### Story B — the customer calls the agent

1. The customer was told (by SMS / WhatsApp / the app) "to reach your delivery
   agent, call **M2** (`+91 80 5000 9876`)."
2. The customer dials **M2**.
3. The call reaches **Vobiz**, which owns M2.
4. Vobiz asks **your server**: "someone dialled M2, what do I do?"
5. Your server looks up: "M2 → connect to the agent `919876511111`, show M2 as
   the caller ID." It replies with the XML instruction.
6. Vobiz calls the agent's real number, showing **M2** as the caller.
7. The agent answers (sees M2, not the customer's real number).
8. Vobiz bridges the two calls. They talk. 🎉

Notice the symmetry: **both stories are identical**, just with M1/M2 and the two
people swapped. That symmetry is the heart of "two-way".

---

## 7. The same story, with technical names

Now we replace the friendly words with the real technical terms, so you can read
the documentation and the code.

- The app dialling the masking number = **the A-leg** (the first call leg).
- Vobiz asking your server what to do = a request to your **Answer URL**
  (sometimes written `answer_url`). It is just a web address on your server that
  Vobiz POSTs to.
- The information Vobiz sends = form fields named `From`, `To`, `CallUUID`,
  `Direction`, `CallStatus`.
  - `From` = the real number of the person who dialled (the caller).
  - `To` = the masking number they dialled (M1 or M2).
  - `CallUUID` = a unique ID for this call (like a receipt number).
- Your server's reply = **Vobiz XML**, a small document starting with `<Response>`.
- The instruction to call the other person and join the calls = the **`<Dial>`**
  element, with a `callerId` attribute set to the masking number, and a
  `<Number>` inside it set to the real destination.
- Vobiz placing the second call and joining them = **the B-leg** + **bridging**.

So the one sentence a professional would say is:

> "When the A-leg hits the Answer URL, the backend resolves the mapping and
> returns `<Response><Dial callerId='M1'><Number>customer</Number></Dial>`, and
> Vobiz bridges the B-leg."

You now understand that whole sentence. Congratulations.

---

## 8. Pictures of both directions

### Flow A — Agent calls Customer (via M1)

```
  Agent's phone        Vobiz (owns M1)            Your server            Customer's phone
       |                     |                          |                       |
   1.  |  dial M1            |                          |                       |
       |-------------------->|                          |                       |
   2.  |                     |  POST /answer            |                       |
       |                     |  From=agent  To=M1       |                       |
       |                     |------------------------->|                       |
   3.  |                     |                          | look up: M1 -> customer
       |                     |  <Dial callerId=M1>      |                       |
       |                     |    <Number>customer</...>|                       |
       |                     |<-------------------------|                       |
   4.  |                     |  call customer AS M1                             |
       |                     |------------------------------------------------>|
   5.  |                     |                          |        customer answers (sees M1)
       |                     |<------------------------------------------------|
   6.  |==================== BRIDGED: agent <-> M1 <-> customer ===============|
```

### Flow B — Customer calls Agent (via M2)

```
  Customer's phone     Vobiz (owns M2)            Your server            Agent's phone
       |                     |                          |                       |
   1.  |  dial M2            |                          |                       |
       |-------------------->|                          |                       |
   2.  |                     |  POST /answer            |                       |
       |                     |  From=customer  To=M2    |                       |
       |                     |------------------------->|                       |
   3.  |                     |                          | look up: M2 -> agent  |
       |                     |  <Dial callerId=M2>      |                       |
       |                     |    <Number>agent</...>   |                       |
       |                     |<-------------------------|                       |
   4.  |                     |  call agent AS M2                                |
       |                     |------------------------------------------------>|
   5.  |                     |                          |        agent answers (sees M2)
       |                     |<------------------------------------------------|
   6.  |==================== BRIDGED: customer <-> M2 <-> agent ===============|
```

---

## 9. The exact messages on the wire

### What Vobiz sends to your Answer URL

It is an HTTP `POST` with `Content-Type: application/x-www-form-urlencoded` (the
same format an old HTML form uses). The body looks like this:

```
From=919876511111&To=918040001234&CallUUID=abc-123&Direction=inbound&CallStatus=ringing
```

In a friendly table:

| Field | Example value | Meaning |
|-------|---------------|---------|
| `From` | `919876511111` | The agent's real number (the caller) |
| `To` | `918040001234` | M1 — the masking number that was dialled |
| `CallUUID` | `abc-123` | Unique ID for this call |
| `Direction` | `inbound` | The call came *into* Vobiz |
| `CallStatus` | `ringing` | Where the call is in its life |

### What your server replies

A small XML document. For "agent calls customer via M1" it is exactly:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Dial callerId="918040001234" timeout="30">
    <Number>919876522222</Number>
  </Dial>
</Response>
```

Read it out loud: *"Response: Dial the number 919876522222 (the customer). While
doing so, show the caller ID 918040001234 (M1). Give them 30 seconds to answer."*

If the caller is **not** allowed (an unregistered number, or M-number we don't
know), we instead reply:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Speak>Sorry, this number is not authorised for your account.</Speak>
  <Hangup reason="rejected"/>
</Response>
```

This says a short voice message and hangs up. Safe and clear.

### Three rules Vobiz expects from your server

1. **Answer within 10 seconds.** If your server is slow, Vobiz gives up and the
   call fails. Keep the lookup fast (a dictionary lookup is instant — good).
2. **Use HTTPS in production.** Plain `http://` is rejected for live numbers.
   Locally we cheat with a tool called *ngrok* that gives us a free HTTPS URL.
3. **Be idempotent.** Vobiz may retry up to 3 times if it doesn't hear back.
   "Idempotent" means: if the same request arrives twice, nothing bad happens.
   Our handler just reads a table and replies, so retries are harmless.

---

## 10. The code, line by line

There are two files. `mappings.py` is the lookup table. `app.py` is the web
server that answers Vobiz.

### `mappings.py` — the lookup table

```python
FE = "919876511111"        # the agent's real number
CUSTOMER = "919876522222"  # the customer's real number
M1 = "918040001234"        # masking number: agent -> customer
M2 = "918050009876"        # masking number: customer -> agent
```

These are just labels for numbers. Nothing happens yet; we are defining who is
who.

```python
@dataclass
class Leg:
    masking_number: str   # the number that was dialled
    allowed_caller: str   # who is permitted to use it
    destination: str      # who to actually connect to
```

A `Leg` is one direction of the relationship. Think of it as one row in our
table. It says three things: the masking number, who is allowed to call it, and
who the call should be connected to.

```python
MAPPINGS = {
    M1: Leg(masking_number=M1, allowed_caller=FE,       destination=CUSTOMER),
    M2: Leg(masking_number=M2, allowed_caller=CUSTOMER, destination=FE),
}
```

This is the whole table, two rows:
- If someone dials **M1**, they must be the **agent**, and we connect them to the
  **customer**.
- If someone dials **M2**, they must be the **customer**, and we connect them to
  the **agent**.

```python
def resolve(to_number, from_number):
    leg = MAPPINGS.get(to_number)            # find the row for the dialled number
    if leg is None or leg.allowed_caller != from_number:
        return None                          # unknown number OR wrong caller -> deny
    return leg                               # all good -> here is the row
```

`resolve` is the brain. Give it "what was dialled" and "who is calling", and it
returns the row if everything checks out, or `None` (meaning "reject this") if
the number is unknown or the caller is not the registered party.

### `app.py` — the web server

```python
@app.post("/answer")
async def answer(From=Form(...), To=Form(...), CallUUID=Form(default=""), ...):
```

This declares the **Answer URL**: a web address `/answer` that accepts a POST.
The `Form(...)` parts pull the fields (`From`, `To`, …) out of the form body that
Vobiz sends.

```python
    leg = mappings.resolve(to_number=To, from_number=From)
    if leg is None:
        xml = response(
            speak("Sorry, this number is not authorised for your account."),
            hangup(reason="rejected"),
        )
        return Response(content=xml, media_type="application/xml")
```

First we ask the brain. If it says `None`, we politely refuse: speak a message,
hang up, done.

```python
    xml = response(
        dial(leg.destination, caller_id=leg.masking_number, timeout=30),
    )
    return Response(content=xml, media_type="application/xml")
```

Otherwise we build the `<Dial>` instruction: dial the destination, show the
masking number as caller ID, 30-second ring. We return it as XML. Vobiz takes it
from here and bridges the call.

That is the **entire** strategy. Two small files. The cleverness is not in the
amount of code — it is in *who dials what* and *what the table says*.

---

## 11. How to run it on your computer

```bash
# 1. go into the project
cd "number-masking-python"

# 2. make a private Python environment (a venv) so we don't mess up your system
python -m venv .venv

# 3. turn the venv on
source .venv/bin/activate           # on Windows: .venv\Scripts\activate

# 4. install the libraries we need
pip install -r requirements.txt

# 5. go into this strategy's folder and start the server
cd 1_two_way_client_hosted
uvicorn app:app --reload --port 8001
```

You should see "Uvicorn running on http://127.0.0.1:8001". That is your server,
listening, waiting for Vobiz (or for your test calls).

---

## 12. Connect it to your REAL Vobiz number

Your server is on your laptop. Vobiz lives on the internet. The internet cannot
reach your laptop directly. We need a **public doorway**. The easiest one is
**ngrok**, a free tool that creates a public HTTPS address that tunnels straight
to your laptop.

```bash
# in a SECOND terminal, while uvicorn keeps running in the first
ngrok http 8001
```

ngrok prints something like:

```
Forwarding   https://bright-otter-1234.ngrok-free.app -> http://localhost:8001
```

That `https://bright-otter-1234.ngrok-free.app` is your **public Answer URL base**.

Now tell Vobiz to use it:

1. Log in to the **Vobiz dashboard**.
2. Go to **Phone Numbers** and find your number `+91 90000 00001`.
3. Set its **Answer URL** to
   `https://bright-otter-1234.ngrok-free.app/answer` (method **POST**).
4. Save.

> ❗ Reminder: this two-way strategy needs **two** masking numbers (M1 and M2).
> You only own one (`+91 90000 00001`). So you can wire up *one* direction now,
> but to demo both directions live you must buy a second number. If you only have
> one number and want a full live demo today, use **Strategy 4 (PIN based)**.

There is currently **no documented REST endpoint** to set the Answer URL on a
number for this account (the number-list API returned "Unauthorised" with this
token), so the dashboard is the way. If Vobiz later exposes an "update number"
API, you can automate this step.

---

## 13. Test without real calls

You do not need to spend money or own two numbers to *prove the logic works*.
We can pretend to be Vobiz and POST the same fields to the server, then read the
XML it returns.

```bash
# pretend the agent dialled M1
python - <<'PY'
import requests
r = requests.post("http://localhost:8001/answer",
                  data={"From": "919876511111", "To": "918040001234"})
print(r.text)
PY
```

You should see a `<Dial callerId="918040001234"><Number>919876522222</Number>`.
That means: "agent dialled M1 → we are connecting to the customer, showing M1."
Perfect.

There is also an automated test file, `test_flows.py`, that checks all four
cases (agent→customer, customer→agent, unregistered caller rejected, unknown
number rejected):

```bash
pytest -q
```

All tests should pass. Green means the brain works.

---

## 14. What can go wrong

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Call connects then drops instantly | Answer URL too slow (>10s) or returned bad XML | Make sure the handler is fast and returns valid `<Response>` |
| "Unauthorised" voice message | The caller's number is not the registered party for that M-number | Add them to the mapping, or check the `From` value |
| Vobiz can't reach your server | ngrok not running, or wrong URL in dashboard | Restart ngrok, paste the new URL, append `/answer` |
| Works in test but not live | Used `http` not `https`, or pointed at the wrong port | Live must be HTTPS; ngrok handles this; check the port |
| Customer sees your agent's real number | You forgot `callerId` on `<Dial>` | Always set `callerId` to the masking number |

---

## 15. Pros, cons, and when to choose this

**Pros**
- **Tight control.** You decide exactly who may call whom, from which number.
- **You own the data.** The mapping never leaves your server.
- **Fewer numbers than one-way.** Two numbers cover a relationship in both
  directions (or reuse two numbers across many pairs if you key on the caller).

**Cons**
- **Registered numbers only.** Because we check `From`, the agent and customer
  must call from known numbers. If the agent borrows a friend's phone, it fails.
- **You run the lookup service.** It must be fast, online, and HTTPS.

**Choose this when:** you want maximum control and you are happy to host and
maintain the mapping service, and your agents/customers always call from known
numbers.

---

## 16. Frequently asked questions

**Q: Why two numbers and not one?**
A: One number cannot tell the two directions apart on its own. See section 4.

**Q: Can two different agent-customer pairs share M1 and M2?**
A: Yes, if your `resolve()` also looks at the caller's real number, not just the
masking number. The sample keeps it simple for learning.

**Q: Does the customer ever learn the agent's real number?**
A: No. The customer only ever sees M1 (when receiving) or dials M2 (when calling).
The agent's real number stays inside your server.

**Q: What happens after the call ends?**
A: Vobiz can POST to a "hangup URL" with the call's duration and result, so you
can log it. That is optional and not required for masking to work.

**Q: Is my agent's number stored in Vobiz?**
A: For this strategy, the mapping lives on *your* server. Vobiz only learns the
destination at the moment it asks your Answer URL.

---

## 17. Glossary

- **Masking number / DID:** a phone number you rent that hides real numbers.
- **FE:** Field Executive — the delivery agent.
- **A-leg:** the first call (the person who dialled the masking number).
- **B-leg:** the second call (Vobiz calling the real destination).
- **Bridge:** joining the A-leg and B-leg into one conversation.
- **Answer URL:** the web address on your server that Vobiz POSTs to for
  instructions when a masking number is dialled.
- **XML:** a simple tag-based text format; Vobiz instructions are written in it.
- **`<Dial>`:** the XML instruction to call someone and bridge.
- **`callerId`:** the number shown to the person being called.
- **E.164:** the clean phone-number format (country code + digits, no symbols).
- **HTTPS:** secure web; required for live Answer URLs.
- **ngrok:** a tool that gives your laptop a temporary public HTTPS address.
- **Idempotent:** safe to repeat; the same request twice causes no harm.
- **Mapping / lookup table:** the list that says which masking number connects
  which two people.
