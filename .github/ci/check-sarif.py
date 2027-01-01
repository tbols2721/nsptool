"""Fail closed on missing analysis, errors, or security severity >= 7."""
import hashlib
import json
from collections import Counter
import math
import sys
from pathlib import Path

def require(value, message):
    if not value:
        raise ValueError(message)


def sarif(folder, source_root=None, reviewed=None):
    # A source-bound review is not a rule suppression. Any source modification
    # invalidates every reviewed result; new locations or duplicates still fail.
    permitted = Counter()
    if reviewed is not None:
        require(source_root is not None, "missing reviewed source root")
        for entry in json.loads(reviewed.read_text()):
            require(entry["path"] == "nsptool.c" and entry["rule"] == "cpp/path-injection",
                    "invalid reviewed result")
            require(isinstance(entry["line"], int) and entry["line"] > 0,
                    "invalid reviewed location")
            path = source_root / entry["path"]
            require(hashlib.sha256(path.read_bytes()).hexdigest() == entry["file_sha256"],
                    "reviewed source changed; reassess path findings")
            key = (entry["rule"], entry["path"], entry["line"])
            require(key not in permitted, "duplicate reviewed result")
            permitted[key] = 1
    seen = Counter()

    reports = sorted(folder.rglob("*.sarif"))
    require(reports, "missing CodeQL SARIF")
    result_count = high = runs = 0
    for report in reports:
        document = json.loads(report.read_bytes())
        require(document.get("version") == "2.1.0", "invalid SARIF version")
        for run in document["runs"]:
            tool = run["tool"]
            require(tool["driver"]["name"] == "CodeQL", "unexpected analysis tool")
            rules = {}
            for component in [tool["driver"], *tool.get("extensions", [])]:
                for rule in component.get("rules", []):
                    if "security-severity" in rule.get("properties", {}):
                        severity = float(rule["properties"]["security-severity"])
                        require(math.isfinite(severity) and 0 <= severity <= 10, "invalid severity")
                        rules[rule["id"]] = severity
                    elif rule["id"] not in rules:
                        rules[rule["id"]] = None
            require(any(v is not None for v in rules.values()), "missing security rule metadata")
            for inv in run.get("invocations", []):
                require(inv.get("executionSuccessful", True), "unsuccessful analysis")
                require(not any(n.get("level") == "error" for n in inv.get("toolExecutionNotifications", [])), "scanner error")
            for result in run["results"]:
                if result.get("kind") in {"pass", "notApplicable"}:
                    continue
                rule = result.get("ruleId") or result.get("rule", {}).get("id")
                require(rule in rules, "unknown rule in analysis")
                result_count += 1
                if (rules[rule] is not None and rules[rule] >= 7) or result.get("level") == "error":
                    locations = result.get("locations", [])
                    if len(locations) == 1 and result.get("level") != "error":
                        physical = locations[0].get("physicalLocation", {})
                        key = (rule, physical.get("artifactLocation", {}).get("uri"),
                               physical.get("region", {}).get("startLine"))
                        if key in permitted:
                            seen[key] += 1
                            if seen[key] <= permitted[key]:
                                print(f"Reviewed intended path result {key[0]} at {key[1]}:{key[2]}")
                                continue
                    high += 1
                    for location in result.get("locations", []):
                        physical = location.get("physicalLocation", {})
                        path = physical.get("artifactLocation", {}).get("uri", "?")
                        line = physical.get("region", {}).get("startLine", "?")
                        print(f"Blocking rule {rule} at {path}:{line}")
            runs += 1
    require(runs, "missing CodeQL run")
    print(f"CodeQL: {runs} runs; {result_count} reported results; {sum((seen & permitted).values())} exact reviewed paths; {high} blocking.")
    require(high == 0, "high-severity or error-level static findings")


if __name__ == '__main__':
    sarif(Path(sys.argv[1]), Path.cwd(), Path(__file__).with_name("reviewed-path-results.json"))
