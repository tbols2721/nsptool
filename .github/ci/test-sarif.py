import json
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest

SARIF = runpy.run_path(str(Path(__file__).with_name("check-sarif.py")))["sarif"]

class Gates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def report(self, severity="6.9", results=True):
        return {"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "CodeQL"}, "extensions": [
            {"rules": [{"id": "sample/rule", "properties": {"security-severity": severity}}]}]},
            "results": [{"ruleId": "sample/rule", "level": "warning"}] if results else []}]}

    def scan(self, doc):
        (self.folder / "result.sarif").write_text(json.dumps(doc))
        SARIF(self.folder)

    def test_sarif_empty_results(self):
        self.scan(self.report(results=False))

    def test_sarif_nonblocking_finding(self):
        self.scan(self.report())

    def test_sarif_high_warning(self):
        with self.assertRaises(ValueError):
            self.scan(self.report("7.0"))

    def test_sarif_no_report(self):
        with self.assertRaises(ValueError):
            SARIF(self.folder)

    def test_sarif_malformed(self):
        with self.assertRaises(ValueError):
            self.scan({"version": "2.1.0", "runs": []})

    def test_sarif_missing_rule(self):
        doc = self.report()
        doc["runs"][0]["results"][0]["ruleId"] = "not-analyzed"
        with self.assertRaises(ValueError):
            self.scan(doc)

    def test_sarif_failing_invocation(self):
        doc = self.report()
        doc["runs"][0]["invocations"] = [{"executionSuccessful": False}]
        with self.assertRaises(ValueError):
            self.scan(doc)

    def test_exact_reviewed_path_and_immutable_source(self):
        root = self.folder / "src"
        root.mkdir()
        src = root / "nsptool.c"
        src.write_bytes(b"operator chosen path")
        baseline = root / "review.json"
        entry = dict(path="nsptool.c", rule="cpp/path-injection", line=5,
                     file_sha256=hashlib.sha256(src.read_bytes()).hexdigest())
        baseline.write_text(json.dumps([entry]))
        doc = self.report("8.0")
        run = doc["runs"][0]
        run["tool"]["extensions"][0]["rules"][0]["id"] = entry["rule"]
        result = {"ruleId": entry["rule"], "level": "warning",
                  "locations": [{"physicalLocation": {
                      "artifactLocation": {"uri": entry["path"]},
                      "region": {"startLine": entry["line"]}}}]}
        run["results"] = [result]
        report = self.folder / "result.sarif"
        def scan():
            report.write_text(json.dumps(doc))
            SARIF(self.folder, root, baseline)
        scan()
        run["results"] = [result, result]
        with self.assertRaises(ValueError):
            scan()
        run["results"] = [result]
        result["locations"][0]["physicalLocation"]["region"]["startLine"] += 1
        with self.assertRaises(ValueError):
            scan()
        result["locations"][0]["physicalLocation"]["region"]["startLine"] -= 1
        result["level"] = "error"
        with self.assertRaises(ValueError):
            scan()
        result["level"] = "warning"
        src.write_bytes(b"changed source")
        with self.assertRaises(ValueError):
            scan()


if __name__ == "__main__":
    unittest.main()
