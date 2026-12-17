import hashlib
import tempfile
import unittest
from pathlib import Path

from trainlab.neural_microscope import build_microscope


class MicroscopeTests(unittest.TestCase):
    def test_pinned_escaped_report_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "report.json"
            data = b'{"schema":"probe","status":"TESTED","note":"<script>alert(1)</script>"}'
            source.write_bytes(data)
            pins = [(source, hashlib.sha256(data).hexdigest())]
            output = root / "view.html"
            receipt = build_microscope(pins, output, authorized_local_only=True)
            page = output.read_text(encoding="utf-8")
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
            self.assertNotIn("<script>", page)
            self.assertIn("Content-Security-Policy", page)
            self.assertEqual(
                receipt["output_sha256"], hashlib.sha256(output.read_bytes()).hexdigest()
            )
            with self.assertRaises(FileExistsError):
                build_microscope(pins, output, authorized_local_only=True)

    def test_authorization_and_hash_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "report.json"
            source.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                build_microscope([(source, "0" * 64)], root / "view.html")
            with self.assertRaises(ValueError):
                build_microscope(
                    [(source, "0" * 64)], root / "view.html", authorized_local_only=True,
                )
            self.assertFalse((root / "view.html").exists())

    def test_duplicate_keys_and_nonfinite_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "report.json"
            for data in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}'):
                source.write_bytes(data)
                with self.assertRaises(ValueError):
                    build_microscope(
                        [(source, hashlib.sha256(data).hexdigest())],
                        root / "view.html", authorized_local_only=True,
                    )


if __name__ == "__main__":
    unittest.main()
