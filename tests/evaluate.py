"""Score a local Agent run, or replay saved tool names without network access."""
import argparse
import json
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:8000/api/v1"


def tool_scores(expected, actual):
    """Case-level set metrics. Only two empty sets count as a correct no-call."""
    want, got = set(expected), set(actual)
    hits = len(want & got)
    exact = want == got
    return {
        "tool_precision": hits / len(got) if got else float(exact),
        "tool_recall": hits / len(want) if want else float(exact),
        "tool_f1": 2 * hits / (len(got) + len(want)) if want or got else 1.0,
        "tool_exact_match": exact,
        "missing_tools": sorted(want - got),
        "extra_tools": sorted(got - want),
    }


def score(cases, records):
    """Join by ID, never by position. Every scheduled case stays in the denominator."""
    ids = {case["id"] for case in cases}
    if not cases or len(cases) != len(ids):
        raise ValueError("Expected a nonempty suite with unique IDs")
    by_id = {}
    for row in records:
        key = row["id"]
        if key not in ids or key in by_id:
            raise ValueError(f"Unknown or duplicate result: {key}")
        by_id[key] = row

    details, durations = [], []
    for case in cases:
        key = case["id"]
        row = by_id.get(key, {"status": "MISSING"})
        status = row["status"]
        if status != "COMPLETED":
            details.append({"id": key, "status": status, "error": row.get("error", status)})
            continue
        actual, kw, ms = row["actual_tools"], row["kw_ok"], row["duration_ms"]
        if (not isinstance(actual, list) or not all(isinstance(t, str) and t for t in actual)
                or not 0 <= kw <= 1 or type(ms) is not int or ms < 0):
            raise ValueError(f"Invalid result: {key}")
        durations.append(ms)
        details.append({"id": key, "status": status, "actual_tools": actual,
                        "kw_ok": kw, "duration_ms": ms, **tool_scores(case["expected_tools"], actual)})

    def mean(field):
        return round(sum(d.get(field, 0) for d in details) / len(cases), 6)

    return {
        "total_cases": len(cases), "completed_cases": len(durations),
        "error_cases": len(cases) - len(durations),
        "tool_precision": mean("tool_precision"), "tool_recall": mean("tool_recall"),
        "tool_f1": mean("tool_f1"), "tool_exact_match": mean("tool_exact_match"),
        "keyword_hit_rate": mean("kw_ok"),
        "avg_duration_ms": int(sum(durations) / len(durations)) if durations else None,
        "details": details,
    }


def collect(client, cases):
    def data(response):
        response.raise_for_status()
        return response.json()["data"]

    try:
        login = data(client.post("/auth/login", json={
            "username": os.getenv("OPSPILOT_USER", "operator"),
            "password": os.getenv("OPSPILOT_PASSWORD", "123456")}))
        client.headers["Authorization"] = "Bearer " + login["access_token"]
    except Exception as exc:
        return [{"id": c["id"], "status": "LOGIN_ERROR", "error": type(exc).__name__} for c in cases]

    records = []
    for case in cases:
        try:
            start = time.perf_counter()
            task = data(client.post("/agent/tasks", json={
                "question": case["question"], "service_name": case.get("service")}))
            report = data(client.get("/agent/tasks/" + task["task_no"]))
            ms = int((time.perf_counter() - start) * 1000)
            status = report["status"]
            if status != "COMPLETED":
                records.append({"id": case["id"], "status": status})
                continue
            tools = [call["tool_name"] for call in report["tool_calls"]]
            text = (report.get("root_cause") or "") + " " + " ".join(report.get("suggestions") or [])
            keys = case["expected_keywords"]
            kw = sum(k in text for k in keys) / len(keys) if keys else 1.0
            records.append({"id": case["id"], "status": status, "actual_tools": tools,
                            "duration_ms": ms, "kw_ok": kw})
        except Exception as exc:
            # A response body may contain credentials or operational data.
            records.append({"id": case["id"], "status": "ERROR", "error": type(exc).__name__})
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="Score a saved JSON report instead of calling the API")
    args = parser.parse_args()
    cases = json.loads((HERE / "test_cases.json").read_text(encoding="utf-8"))
    mode = "replay" if args.replay else "live"
    output = HERE / f"eval_{mode}.json"
    if args.replay:
        if args.replay.resolve() == output.resolve():
            parser.error("Replay input and output must differ")
        records = json.loads(args.replay.read_text(encoding="utf-8"))["details"]
    else:
        import httpx
        with httpx.Client(base_url=BASE, timeout=60) as client:
            records = collect(client, cases)
    report = {"mode": mode, **score(cases, records)}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "details"}, indent=2))
    print(f"Saved {output}")
    return int(report["error_cases"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
