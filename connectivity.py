import socket
import time

import psycopg2
import requests


CONNECTIVITY_TIMEOUT_SECONDS = 4
SLOW_CONNECTION_THRESHOLD_SECONDS = 2.5


def _base_result(name, check_type):
    return {
        "name": name,
        "type": check_type,
        "ok": False,
        "reachable": False,
        "slow": False,
        "elapsed": None,
        "status_code": None,
        "error": None,
    }


def ping_http_target(name, url):
    result = _base_result(name, "http")
    start_time = time.monotonic()

    try:
        response = requests.get(url, timeout=CONNECTIVITY_TIMEOUT_SECONDS)
        elapsed = time.monotonic() - start_time
        result.update({
            "ok": response.status_code < 500 and elapsed <= SLOW_CONNECTION_THRESHOLD_SECONDS,
            "reachable": response.status_code < 500,
            "slow": elapsed > SLOW_CONNECTION_THRESHOLD_SECONDS,
            "elapsed": elapsed,
            "status_code": response.status_code,
        })
    except requests.Timeout:
        result.update({
            "slow": True,
            "elapsed": CONNECTIVITY_TIMEOUT_SECONDS,
            "error": "timeout",
        })
    except requests.RequestException as e:
        result["error"] = e.__class__.__name__

    return result


def ping_database(name, database_config):
    result = _base_result(name, "database")
    start_time = time.monotonic()

    try:
        conn = psycopg2.connect(connect_timeout=CONNECTIVITY_TIMEOUT_SECONDS, **database_config)
        cur = conn.cursor()
        cur.execute("SELECT 1;")
        cur.fetchone()
        cur.close()
        conn.close()

        elapsed = time.monotonic() - start_time
        result.update({
            "ok": elapsed <= SLOW_CONNECTION_THRESHOLD_SECONDS,
            "reachable": True,
            "slow": elapsed > SLOW_CONNECTION_THRESHOLD_SECONDS,
            "elapsed": elapsed,
        })
    except Exception as e:
        result["error"] = e.__class__.__name__

    return result


def ping_tcp_target(name, host, port):
    result = _base_result(name, "tcp")
    start_time = time.monotonic()

    try:
        with socket.create_connection((host, port), timeout=CONNECTIVITY_TIMEOUT_SECONDS):
            elapsed = time.monotonic() - start_time
            result.update({
                "ok": elapsed <= SLOW_CONNECTION_THRESHOLD_SECONDS,
                "reachable": True,
                "slow": elapsed > SLOW_CONNECTION_THRESHOLD_SECONDS,
                "elapsed": elapsed,
            })
    except socket.timeout:
        result.update({
            "slow": True,
            "elapsed": CONNECTIVITY_TIMEOUT_SECONDS,
            "error": "timeout",
        })
    except OSError as e:
        result["error"] = e.__class__.__name__

    return result


def check_connectivity(targets):
    results = []
    for target in targets:
        check_type = target.get("type", "http")

        if check_type == "http":
            results.append(ping_http_target(target["name"], target["url"]))
        elif check_type == "database":
            results.append(ping_database(target["name"], target["config"]))
        elif check_type == "tcp":
            results.append(ping_tcp_target(target["name"], target["host"], target["port"]))

    return {
        "ok": all(result["ok"] for result in results),
        "reachable": all(result["reachable"] for result in results),
        "slow": any(result["slow"] for result in results),
        "results": results,
    }


def format_elapsed(result):
    elapsed = result.get("elapsed")
    if elapsed is None:
        return ""
    return f" ({elapsed:.1f}s)"


def format_status_line(result):
    if result["ok"]:
        return f"✅ {result['name']}: good{format_elapsed(result)}"
    if result["slow"]:
        return f"⚠️ {result['name']}: slow or timeout"
    if result["status_code"]:
        return f"⚠️ {result['name']}: server error {result['status_code']}"
    return f"⚠️ {result['name']}: connection problem"
