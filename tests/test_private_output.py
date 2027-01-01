"""Exercise real download-file helper without physical calculator access."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PrivateOutputTests(unittest.TestCase):
    def test_download_output(self):
        # Isolate the function's real production translation unit with the
        # compiler/linker discarding unrelated hardware-only code.
        upstream = ROOT / "build" / "libnspire" / "src"
        if not upstream.is_dir():
            self.skipTest("run build.sh first")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            helper = d / "helper.c"
            helper.write_text('#define main original_main\n#include "nsptool.c"\n#undef main\n'
                              'int main(int argc, char **argv) { return argc != 2 || write_file(argv[1], "new", 3); }\n')
            exe=d/"write-helper"
            subprocess.run(["gcc","-ffunction-sections","-fdata-sections","-Wl,--gc-sections",
                            "-I"+str(ROOT),"-I"+str(upstream),"-I"+str(upstream/"api"),
                            str(helper),"-o",str(exe)],check=True)
            out=d/"out"
            def run(path):
                return subprocess.run([str(exe),str(path)],timeout=5,capture_output=True).returncode
            self.assertEqual(run(out),0)
            self.assertEqual(out.read_bytes(),b"new")
            self.assertEqual(out.stat().st_mode & 0o777,0o600)
            out.chmod(0o666)
            out.write_bytes(b"old payload")
            self.assertEqual(run(out),0)
            self.assertEqual(out.stat().st_mode & 0o777,0o600)
            self.assertEqual(out.read_bytes(),b"new")
            link=d/"link"
            link.symlink_to(out)
            self.assertNotEqual(run(link),0)
            self.assertEqual(out.read_bytes(),b"new")
            alias=d/"alias"
            alias.hardlink_to(out)
            self.assertNotEqual(run(alias),0)
            self.assertEqual(out.read_bytes(),b"new")
            fifo=d/"pipe"
            os.mkfifo(fifo)
            self.assertNotEqual(run(fifo),0)

if __name__=="__main__":
    unittest.main()
