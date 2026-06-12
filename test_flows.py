from fastapi.testclient import TestClient

import mappings
from app import app

client = TestClient(app)


def test_fe_calls_customer_via_m1():
    # Agent dials M1 -> customer is dialled and SEES M2 (cross-mapped caller ID).
    r = client.post("/answer", data={"From": mappings.FE, "To": mappings.M1})
    assert r.status_code == 200
    body = r.text
    assert f'callerId="{mappings.M2}"' in body
    assert f"<Number>{mappings.CUSTOMER}</Number>" in body


def test_customer_calls_fe_via_m2():
    # Customer dials M2 -> agent is dialled and SEES M1 (cross-mapped caller ID).
    r = client.post("/answer", data={"From": mappings.CUSTOMER, "To": mappings.M2})
    body = r.text
    assert f'callerId="{mappings.M1}"' in body
    assert f"<Number>{mappings.FE}</Number>" in body


def test_unregistered_caller_rejected():
    r = client.post("/answer", data={"From": "910000000000", "To": mappings.M1})
    assert "<Hangup" in r.text
    assert "<Dial" not in r.text


def test_unknown_masking_number_rejected():
    r = client.post("/answer", data={"From": mappings.FE, "To": "910000000001"})
    assert "<Hangup" in r.text
