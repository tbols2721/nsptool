"""Offline regression check for stale generated build state."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildTests(unittest.TestCase):
    def test_rebuild_ignores_stale_generated_sources_and_objects(self):
        # The normal validation flow runs build.sh before the tests. Reuse
        # its cached revision so this test neither downloads nor contacts USB.
        upstream = ROOT / "build" / "libnspire"
        if not upstream.is_dir():
            self.skipTest("run ./build.sh first to prepare the pinned dependency")
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            for name in ("build.sh", "nsptool.c", "ospkg.c", "ospkg.h",
                         "sha256.c", "sha256.h"):
                shutil.copy2(ROOT / name, checkout / name)
            shutil.copytree(ROOT / "patches", checkout / "patches")
            build = checkout / "build"
            build.mkdir()
            subprocess.run(["git", "clone", "--quiet", "--shared", str(upstream),
                            str(build / "libnspire")], check=True)
            usbdev = ROOT / "build" / "usbdev"
            if usbdev.is_dir():
                shutil.copytree(usbdev, build / "usbdev", symlinks=True)
            source = build / "libnspire-src" / "src"
            source.mkdir(parents=True)
            stale_source = source / "obsolete_test.c"
            stale_source.write_text("#error stale generated source was compiled\n")
            objects = build / "obj"
            objects.mkdir()
            stale_object = objects / "obsolete_test.o"
            stale_object.write_bytes(b"not an object file")
            result = subprocess.run(["bash", "build.sh"], cwd=checkout,
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(stale_source.read_text(),
                             "#error stale generated source was compiled\n")
            self.assertEqual(stale_object.read_bytes(), b"not an object file")
            status = subprocess.check_output(
                ["git", "-C", str(build / "libnspire"), "status", "--porcelain"],
                text=True)
            self.assertEqual(status, "")
            self.assertEqual(list(build.glob("work.*")), [])
            help_result = subprocess.run([str(checkout / "nsptool"), "--help"],
                                         capture_output=True, text=True, timeout=5)
            self.assertEqual(help_result.returncode, 0)
            self.assertIn("usage:", help_result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
