from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import gzip
import lzma
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location("verify_n1_image", ROOT / "scripts/verify-n1-image.py")
verify = module_from_spec(spec)
spec.loader.exec_module(verify)


def make_mbr(partitions=2, signature=b"\x55\xaa"):
    data = bytearray(512)
    for index in range(partitions):
        offset = 446 + index * 16
        data[offset + 4] = 0x83
        data[offset + 8:offset + 12] = (1 + index * 2).to_bytes(4, "little")
        data[offset + 12:offset + 16] = (2).to_bytes(4, "little")
    data[510:512] = signature
    return bytes(data) + b'\0' * (4 * 512)


class VerifyImageTests(unittest.TestCase):
    def test_raw_image(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "n1.img"
            image.write_bytes(make_mbr())
            self.assertEqual(verify.validate_image(image), 2)

    def test_gzip_and_xz_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gz = root / "n1.img.gz"
            xz = root / "n1.img.xz"
            with gzip.open(gz, "wb") as stream:
                stream.write(make_mbr())
            with lzma.open(xz, "wb") as stream:
                stream.write(make_mbr())
            self.assertEqual(verify.validate_image(gz), 2)
            self.assertEqual(verify.validate_image(xz), 2)

    def test_rejects_bad_partition_table(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "bad.img"
            image.write_bytes(make_mbr(partitions=1))
            with self.assertRaisesRegex(ValueError, "Expected boot and rootfs"):
                verify.validate_image(image)

    def test_rejects_bad_signature(self):
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "bad.img"
            image.write_bytes(make_mbr(signature=b"\x00\x00"))
            with self.assertRaisesRegex(ValueError, "Missing MBR signature"):
                verify.validate_image(image)

    def test_network_and_driver_contract(self):
        network = (ROOT / "files/etc/uci-defaults/99-n1-router").read_text()
        modules = set((ROOT / "files/etc/modules.d/90-n1-network").read_text().split())
        for expected in ("192.168.3.1", "br-lan", "wan"):
            self.assertIn(expected, network)
        self.assertTrue({"brcmfmac", "rtw88_8821cu", "cdc_ether", "cdc_ncm", "r8152", "ax88179_178a", "rndis_host"} <= modules)


if __name__ == "__main__":
    unittest.main()
