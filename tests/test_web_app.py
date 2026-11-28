"""End-to-end HTTP tests for the live Smart Life Planner web application."""

import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from utils.data_manager import DataManager
from web_app import create_server


@pytest.fixture
def live_server_url(isolated_env: DataManager):
    """Start an isolated ThreadingHTTPServer on an ephemeral localhost port."""
    server, _ = create_server(host="127.0.0.1", port=0, base_dir=isolated_env.base_dir)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def _request_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    if payload is None:
        req = Request(url, method="GET")
    else:
        data = json.dumps(payload).encode("utf-8")
        req = Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _request_bytes(url: str) -> tuple[int, dict, bytes]:
    try:
        with urlopen(url) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except HTTPError as err:
        return err.code, dict(err.headers), err.read()


def test_web_index_and_initial_state(live_server_url: str):
    status, _, raw_html = _request_bytes(f"{live_server_url}/")
    assert status == 200
    assert b"Smart Life Planner" in raw_html

    st, payload = _request_json(f"{live_server_url}/api/state")
    assert st == 200
    assert payload["ok"] is True
    assert len(payload["state"]["destinations"]) >= 9
    assert payload["state"]["developer"]["github_username"] == "muhammadwasifaiz"


def test_web_trip_flow_optimization_cancel_confirm_and_pdf_download(live_server_url: str):
    # Create over-budget Hunza trip
    st, res = _request_json(
        f"{live_server_url}/api/trip/create",
        {
            "available_budget": 90000,
            "travellers": 4,
            "destination_type": "Any",
            "destination_name": "Hunza",
            "departure_city": "Islamabad",
            "days": 4,
            "nights": 3,
            "travel_category": "Standard",
            "transport_preference": "Bus",
            "accommodation_preference": "Standard Hotel",
        },
    )
    assert st == 200
    cur = res["state"]["trip"]["current"]
    assert cur["feasibility"]["is_feasible"] is False
    assert cur["optimization"]["ranked_alternatives"]

    # PDF refused before confirmation
    pdf_st, _, pdf_err = _request_bytes(f"{live_server_url}/api/trip/pdf")
    assert pdf_st == 400
    assert b"Confirm" in pdf_err

    # Apply top feasible alternative & confirm
    st2, res2 = _request_json(f"{live_server_url}/api/trip/apply-alternative", {"index": 0})
    assert st2 == 200
    assert res2["state"]["trip"]["current"]["feasibility"]["is_feasible"] is True

    st3, _ = _request_json(f"{live_server_url}/api/trip/confirm", {})
    assert st3 == 200

    # Modify draft and cancel -> confirmed trip stays intact
    st_mod, _ = _request_json(f"{live_server_url}/api/trip/modify", {"available_budget": 10000})
    assert st_mod == 200
    st_can, res_can = _request_json(f"{live_server_url}/api/trip/cancel", {})
    assert st_can == 200
    assert res_can["state"]["trip"]["current"]["plan"]["available_budget"] == 90000.0

    # Download Trip PDF directly
    pdf_st2, headers, pdf_bytes = _request_bytes(f"{live_server_url}/api/trip/pdf")
    assert pdf_st2 == 200
    assert headers.get("Content-Type") == "application/pdf"
    assert "attachment;" in headers.get("Content-Disposition", "")
    assert pdf_bytes.startswith(b"%PDF-")


def test_web_budget_flow_overspending_and_pdf_download(live_server_url: str):
    st, _ = _request_json(
        f"{live_server_url}/api/budget/create",
        {"month": "2026-11", "budget_type": "Home & Kitchen", "total_available": 90000},
    )
    assert st == 200

    # Refuse PDF before confirmation
    pdf_st, _, _ = _request_bytes(f"{live_server_url}/api/budget/pdf")
    assert pdf_st == 400

    _request_json(
        f"{live_server_url}/api/budget/category/add",
        {"category_name": "Solar Maintenance", "planned_amount": 10000},
    )
    _request_json(
        f"{live_server_url}/api/budget/category/planned",
        {"category_name": "Grocery", "planned_amount": 20000},
    )
    st_exp, res_exp = _request_json(
        f"{live_server_url}/api/budget/expense/add",
        {
            "category": "Grocery",
            "amount": 24000,
            "description": "Monthly groceries",
            "date": "2026-11-05",
        },
    )
    assert st_exp == 200
    summary = res_exp["state"]["budget"]["current"]["summary"]
    assert summary["total_actual"] == 24000.0
    assert [c["category"] for c in summary["overspending_categories"]] == ["Grocery"]

    # Confirm and download Budget PDF
    st_conf, _ = _request_json(f"{live_server_url}/api/budget/confirm", {})
    assert st_conf == 200

    pdf_st2, headers, pdf_bytes = _request_bytes(f"{live_server_url}/api/budget/pdf")
    assert pdf_st2 == 200
    assert headers.get("Content-Type") == "application/pdf"
    assert "attachment;" in headers.get("Content-Disposition", "")
    assert pdf_bytes.startswith(b"%PDF-")

    # Also download via Previous Reports endpoint
    _, state_after = _request_json(f"{live_server_url}/api/state")
    report_id = state_after["state"]["reports"][0]["report_id"]
    rep_st, rep_headers, rep_bytes = _request_bytes(
        f"{live_server_url}/api/reports/download?report_id={report_id}"
    )
    assert rep_st == 200
    assert rep_headers.get("Content-Type") == "application/pdf"
    assert rep_bytes.startswith(b"%PDF-")
