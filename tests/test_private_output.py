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

    def test_backup_descriptor_helpers(self):
        upstream = ROOT / "build" / "libnspire" / "src"
        self.assertTrue(upstream.is_dir(), "run build.sh first")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            helper = d / "backup_helper.c"
            helper.write_text(r'''#define main original_main
#include "nsptool.c"
#undef main
int main(int argc, char **argv) {
    char *storage, *leaf, remote[16];
    if (argc != 4) return 99;
    if (!strcmp(argv[1], "remote"))
        return remote_path(remote, sizeof(remote), argv[2], argv[3]);
    int parent = open_parent(argv[2], &storage, &leaf);
    if (parent < 0) return 1;
    int result;
    if (!strcmp(argv[1], "dir")) {
        int child = new_directory(parent, leaf);
        result = child < 0;
        if (child >= 0) {
            result = write_file_at(child, argv[3], "new", 3, 1);
            close(child);
        }
    } else result = write_file_at(parent, leaf, "new", 3, 1);
    close(parent);
    free(storage);
    return result;
}
''')
            exe = d / "backup-helper"
            subprocess.run(["gcc", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                            "-I"+str(ROOT), "-I"+str(upstream), "-I"+str(upstream/"api"),
                            str(helper), "-o", str(exe)], check=True)
            def run(mode, path, name="file"):
                return subprocess.run([str(exe), mode, str(path), name],
                                      timeout=5, capture_output=True).returncode
            out = d/"out"
            self.assertEqual(run("dir", out), 0)
            self.assertEqual(out.stat().st_mode & 0o777, 0o700)
            self.assertEqual((out/"file").read_bytes(), b"new")
            self.assertEqual((out/"file").stat().st_mode & 0o777, 0o600)
            self.assertNotEqual(run("dir", out), 0)
            self.assertNotEqual(run("file", out/"file"), 0)
            outside = d/"outside"
            outside.mkdir()
            link = d/"alias"
            link.symlink_to(outside, target_is_directory=True)
            self.assertNotEqual(run("dir", link), 0)
            self.assertNotEqual(run("dir", link/"nested"), 0)
            self.assertNotEqual(run("file", link/"file"), 0)
            self.assertEqual(list(outside.iterdir()), [])
            existing = out/"existing"
            existing.write_bytes(b"keep")
            hard = out/"hard"
            hard.hardlink_to(existing)
            fifo = out/"fifo"
            os.mkfifo(fifo)
            for path in (existing, hard, fifo):
                self.assertNotEqual(run("file", path), 0)
            self.assertEqual(existing.read_bytes(), b"keep")
            self.assertEqual(run("remote", "/", "valid"), 0)
            for name in ("", ".", "..", "a/b", "a"*16):
                self.assertNotEqual(run("remote", "/", name), 0)

if __name__=="__main__":
    unittest.main()
