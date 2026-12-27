"""Self-contained tests for tools/tb520fu (no network, no private images)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import random
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import monitor_ci  # noqa: E402
import pack_image as pi  # noqa: E402

EOF_MARK = 0x0FFFFFFF
TOML = '[darwinboot]\nversion = 1\nargs = "serial=3 tb710fu-cam=0 wifi=4"\n'


def make_fat32(total_bytes: int = 1 << 20, bps: int = 512, spc: int = 1) -> bytearray:
    """Build a minimal but valid FAT32 volume with an empty root directory."""
    buf = bytearray(total_bytes)
    reserved, fats = 1, 2
    total_sec = total_bytes // bps
    spf = 1
    for _ in range(16):
        clusters = (total_sec - reserved - fats * spf) // spc
        need = ((clusters + 2) * 4 + bps - 1) // bps
        if need == spf:
            break
        spf = need
    struct.pack_into("<HBHB", buf, 11, bps, spc, reserved, fats)
    buf[21] = 0xF8
    struct.pack_into("<I", buf, 32, total_sec)
    struct.pack_into("<I", buf, 36, spf)
    struct.pack_into("<I", buf, 44, 2)
    buf[82:90] = b"TESTFAT "
    buf[510:512] = b"\x55\xaa"
    for i in range(fats):
        struct.pack_into("<II", buf, (reserved + i * spf) * bps, 0x0FFFFFF8, 0x0FFFFFFF)
    fs = pi.Fat32(buf)
    fs.set_fat(2, EOF_MARK)
    return buf


def add_file(fs: pi.Fat32, name: bytes, data: bytes) -> None:
    need = (len(data) + fs.csz - 1) // fs.csz
    chain = fs.free_clusters()[:need]
    for i, cl in enumerate(chain):
        fs.set_fat(cl, chain[i + 1] if i + 1 < len(chain) else EOF_MARK)
    for i, cl in enumerate(chain):
        o = fs.cl_off(cl)
        fs.buf[o:o + fs.csz] = data[i * fs.csz:(i + 1) * fs.csz].ljust(fs.csz, b"\0")
    root = fs.cl_off(fs.root_cluster)
    for off in range(root, root + fs.csz, 32):
        if fs.buf[off] == 0:
            entry = bytearray(32)
            entry[:11] = name.ljust(11)
            entry[11] = 0x20
            struct.pack_into("<H", entry, 20, chain[0] >> 16)
            struct.pack_into("<H", entry, 26, chain[0] & 0xFFFF)
            struct.pack_into("<I", entry, 28, len(data))
            fs.buf[off:off + 32] = entry
            return
    raise AssertionError("root directory full")


def make_boot_image(kernel: bytes, toml: bytes) -> bytes:
    """Synthesize a structurally valid boot image (UEFI FD left blank)."""
    fat = bytearray(pi.FAT_SIZE)
    small = make_fat32()
    small_fs = pi.Fat32(small)
    add_file(small_fs, pi.KERNEL_NAME, pi.lzma1_compress(kernel))
    add_file(small_fs, pi.TOML_NAME, toml)
    fat[: len(small)] = small
    pi.compensate_crc(fat, pi.Fat32(fat))
    decomp = bytearray(pi.SHIM_SIZE + pi.UEFI_FD_SIZE + pi.FAT_SIZE)
    decomp[pi.SHIM_SIZE + 40:pi.SHIM_SIZE + 44] = b"_FVH"
    decomp[-pi.FAT_SIZE:] = fat
    blob = pi.compress_payload(decomp, b"\xd0\x0d\xfe\xed" + bytes(60))
    hdr = bytearray(pi.PAGE)
    hdr[:8] = b"ANDROID!"
    struct.pack_into("<II", hdr, 8, len(blob), 0)
    struct.pack_into("<I", hdr, 40, 4)
    struct.pack_into("<I", hdr, 1580, pi.PAGE)
    kpad = pi.align_up(len(blob))
    image = bytes(hdr) + blob + bytes(kpad - len(blob)) + b"\xab" * pi.PAGE
    assert len(image) % pi.PAGE == 0
    return image


class Gf2CrcTests(unittest.TestCase):
    def test_shift_zeros_matches_appending_zero_bytes(self):
        rng = random.Random(520)
        for _ in range(25):
            x = rng.randbytes(4)
            n = rng.randrange(0, 5000)
            linear = pi.crc32(x) ^ pi.crc32(b"\0\0\0\0")
            self.assertEqual(pi.crc32_shift_zeros(linear, n),
                             pi.crc32(x + bytes(n)) ^ pi.crc32(b"\0" * (n + 4)))

    def test_compensation_hits_target_on_random_streams(self):
        rng = random.Random(19)
        for _ in range(8):
            buf = bytearray(rng.randbytes(4096))
            pos = rng.randrange(0, 4000) * 1
            pos -= pos % 4
            mask = pi.compensation_mask(pi.crc32(buf), pi.TARGET_CRC, len(buf) - (pos + 4))
            struct.pack_into("<I", buf, pos, struct.unpack_from("<I", buf, pos)[0] ^ mask)
            self.assertEqual(pi.crc32(buf), pi.TARGET_CRC)

    def test_solve_gf2_round_trip(self):
        rng = random.Random(7)
        cols = [rng.getrandbits(32) for _ in range(32)]
        while True:
            try:
                mask = rng.getrandbits(32)
                expected = pi.gf2_mat_vec(cols, mask)
                self.assertEqual(pi.solve_gf2_32(cols, expected), mask)
                return
            except pi.ImageError:
                cols = [rng.getrandbits(32) for _ in range(32)]


class Fat32Tests(unittest.TestCase):
    def setUp(self):
        self.buf = make_fat32()
        self.fs = pi.Fat32(self.buf)
        add_file(self.fs, pi.TOML_NAME, TOML.encode())
        add_file(self.fs, pi.KERNEL_NAME, pi.lzma1_compress(b"tiny-kernel"))

    def test_read_and_grow_shrink(self):
        self.assertEqual(self.fs.read_file(pi.TOML_NAME), TOML.encode())
        big = b"x" * (self.fs.csz * 3 + 17)
        self.fs.write_file(pi.TOML_NAME, big)
        self.assertEqual(self.fs.read_file(pi.TOML_NAME), big)
        self.assertTrue(self.fs.fat_copies_identical())
        free_after_grow = len(self.fs.free_clusters())
        self.fs.write_file(pi.TOML_NAME, TOML.encode())
        self.assertEqual(self.fs.read_file(pi.TOML_NAME), TOML.encode())
        self.assertGreater(len(self.fs.free_clusters()), free_after_grow)
        self.assertEqual(self.fs.list_root().sort(), [pi.TOML_NAME, pi.KERNEL_NAME].sort())

    def test_no_space_raises(self):
        with self.assertRaisesRegex(pi.ImageError, "free FAT clusters"):
            self.fs.write_file(pi.TOML_NAME, bytes(self.fs.tot_cl * self.fs.csz))

    def test_compensate_crc_in_free_cluster(self):
        pi.compensate_crc(self.buf, self.fs)
        self.assertEqual(pi.crc32(self.buf), pi.TARGET_CRC)
        self.assertEqual(pi.lzma1_decompress(self.fs.read_file(pi.KERNEL_NAME)), b"tiny-kernel")


class BootArgsTests(unittest.TestCase):
    def test_rejects_destructive_and_oversized(self):
        for bad in ("tb710fu-cam=0 data-reset=1", "tb710fu-cam=0 data-reset=2", "tb710fu-cam=0 " + "x" * pi.BOOT_ARGS_LIMIT):
            with self.subTest(bad=bad[:30]), self.assertRaises(pi.ImageError):
                pi.validate_boot_args(bad)
        with self.assertRaisesRegex(pi.ImageError, "tb710fu-cam=0"):
            pi.validate_boot_args("serial=3")
        self.assertEqual(pi.validate_boot_args("serial=3", allow_cam=True), 8)

    def test_edit_args(self):
        base = "serial=3 debug=0x14e tb710fu-cam=0"
        self.assertEqual(pi.edit_boot_args(base, ["tb710fu-iris33=0"], ["debug=0x14e"]),
                         "serial=3 tb710fu-cam=0 tb710fu-iris33=0")
        self.assertEqual(pi.edit_boot_args(base, ["debug=0x14e", "x=1"], []), base + " x=1")
        with self.assertRaisesRegex(pi.ImageError, "refusing to remove"):
            pi.edit_boot_args(base, [], ["tb710fu-cam=0"])
        self.assertEqual(pi.edit_boot_args(base, [], ["tb710fu-cam=0"], allow_cam=True), "serial=3 debug=0x14e")
        with self.assertRaises(pi.ImageError):
            pi.edit_boot_args(base, ["data-reset=1"], [])
        remaining = pi.BOOT_ARGS_LIMIT - 1 - len(base) - 1 - len("p=")
        long_ok = "p=" + "a" * remaining
        self.assertEqual(len(pi.edit_boot_args(base, [long_ok], []).encode()), pi.BOOT_ARGS_LIMIT - 1)
        with self.assertRaisesRegex(pi.ImageError, "budget"):
            pi.edit_boot_args(base, [long_ok + "a"], [])

    def test_write_boot_args_preserves_toml(self):
        buf = make_fat32()
        fs = pi.Fat32(buf)
        add_file(fs, pi.TOML_NAME, TOML.encode())
        pi.write_boot_args(fs, "serial=3 tb710fu-cam=0 wifi=5")
        text = fs.read_file(pi.TOML_NAME).decode()
        self.assertIn('[darwinboot]\nversion = 1\n', text)
        self.assertIn('args = "serial=3 tb710fu-cam=0 wifi=5"', text)
        self.assertEqual(pi.read_boot_args(fs), "serial=3 tb710fu-cam=0 wifi=5")


class BootImageTests(unittest.TestCase):
    def test_v2_header_and_alignment(self):
        blob = b"\x1f\x8b\x08\x00" + bytes(4100)
        hdr = bytearray(pi.PAGE)
        hdr[:8] = b"ANDROID!"
        struct.pack_into("<II", hdr, 8, len(blob), 0)
        struct.pack_into("<I", hdr, 24, 0)
        struct.pack_into("<I", hdr, 36, pi.PAGE)
        struct.pack_into("<I", hdr, 40, 2)
        data = bytes(hdr) + blob + bytes(pi.align_up(len(blob)) - len(blob))
        bi = pi.BootImage(data)
        self.assertEqual(bi.version, 2)
        out = bi.repack(blob + bytes(10))
        self.assertEqual(len(out) % pi.PAGE, 0)
        self.assertEqual(struct.unpack_from("<I", out, 8)[0], len(blob) + 10)
        with self.assertRaises(pi.ImageError):
            pi.BootImage(b"NOPE" + bytes(pi.PAGE))
        with self.assertRaises(pi.ImageError):
            pi.BootImage(data[:-4096])

    def test_lzma_round_trip_and_corruption(self):
        payload = bytes(random.Random(3).randbytes(70000))
        blob = pi.lzma1_compress(payload)
        self.assertEqual(pi.lzma1_decompress(blob), payload)
        with self.assertRaises(pi.ImageError):
            pi.lzma1_decompress(blob[:20] + blob[21:])
        with self.assertRaises(pi.ImageError):
            pi.lzma1_decompress(b"\x5d" + bytes(20))


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.kernel = bytes(random.Random(99).randbytes(300_000)) + hashlib.sha256(b"fw").digest()
        cls.image = make_boot_image(cls.kernel, TOML.encode())
        cls.src = cls.root / "base.img"
        cls.src.write_bytes(cls.image)
        cls.sha = hashlib.sha256(cls.image).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = pi.main(list(argv))
        return code, out.getvalue()

    def test_verify_only_is_read_only(self):
        before = self.src.read_bytes()
        listing = sorted(p.name for p in self.root.iterdir())
        code, out = self.run_tool("--verify-only", "--src", str(self.src), "--skip-uefi-check",
                                  "--check-sha256-hex", hashlib.sha256(b"fw").hexdigest())
        self.assertEqual(code, 0, out)
        self.assertIn("VERIFY PASS", out)
        self.assertIn(hashlib.sha256(self.kernel).hexdigest(), out)
        self.assertIn("boot-args", out)
        self.assertEqual(self.src.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), listing)

    def test_verify_only_detects_bad_marker(self):
        code, out = self.run_tool("--verify-only", "--src", str(self.src), "--skip-uefi-check",
                                  "--check-marker", "not-present-marker")
        self.assertEqual(code, 1)
        self.assertIn("marker missing", out)

    def test_pack_append_arg_and_readback(self):
        dst = self.root / "out.img"
        code, out = self.run_tool("--src", str(self.src), "--dst", str(dst), "--skip-uefi-check",
                                  "--append-arg", "debug=0x14e", "--check-marker", "fw")
        self.assertEqual(code, 0, out)
        self.assertIn("READBACK VERIFY PASS", out)
        self.assertIn("debug=0x14e", out)
        report = pi.verify_image(dst.read_bytes(), skip_uefi=True)
        self.assertEqual(report["boot_args"], "serial=3 tb710fu-cam=0 wifi=4 debug=0x14e")
        self.assertEqual(report["kernel_sha256"], hashlib.sha256(self.kernel).hexdigest())
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(), self.sha)

    def test_pack_kernel_zip_and_remove_arg(self):
        kz = self.root / "prelink.zip"
        new_kernel = bytes(random.Random(5).randbytes(120_000)) + b"MARKER-FW"
        with zipfile.ZipFile(kz, "w") as zf:
            zf.writestr(pi.KERNEL_MEMBER, new_kernel)
        dst = self.root / "kernel.img"
        code, out = self.run_tool("--src", str(self.src), "--dst", str(dst), "--skip-uefi-check",
                                  "--kernel-zip", str(kz), "--remove-arg", "wifi=4", "--check-marker", "MARKER-FW")
        self.assertEqual(code, 0, out)
        report = pi.verify_image(dst.read_bytes(), skip_uefi=True)
        self.assertEqual(report["kernel_sha256"], hashlib.sha256(new_kernel).hexdigest())
        self.assertEqual(report["boot_args"], "serial=3 tb710fu-cam=0")

    def test_refuses_to_overwrite_source(self):
        code, out = self.run_tool("--src", str(self.src), "--dst", str(self.src), "--skip-uefi-check",
                                  "--append-arg", "debug=0x14e")
        self.assertEqual(code, 1)
        self.assertIn("refusing to overwrite", out)
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(), self.sha)

    def test_refuses_data_reset_and_missing_cam_without_writing(self):
        for argv in (("--append-arg", "data-reset=1"), ("--remove-arg", "tb710fu-cam=0"), ("--append-arg", "z=" + "a" * 1100)):
            dst = self.root / "never.img"
            with self.subTest(argv=argv):
                code, out = self.run_tool("--src", str(self.src), "--dst", str(dst), "--skip-uefi-check", *argv)
                self.assertEqual(code, 1, out)
                self.assertFalse(dst.exists())

    def test_allow_cam(self):
        dst = self.root / "nocam.img"
        code, out = self.run_tool("--src", str(self.src), "--dst", str(dst), "--skip-uefi-check",
                                  "--remove-arg", "tb710fu-cam=0", "--allow-cam")
        self.assertEqual(code, 0, out)
        self.assertNotIn("tb710fu-cam=0", pi.verify_image(dst.read_bytes(), skip_uefi=True, require_cam=False)["boot_args"])
        with self.assertRaises(pi.ImageError):
            pi.verify_image(dst.read_bytes(), skip_uefi=True)


class MonitorArgsTests(unittest.TestCase):
    def test_parse_inputs_and_urls(self):
        self.assertEqual(monitor_ci.parse_inputs(["stage=prelink", "a=b=c"]), {"stage": "prelink", "a": "b=c"})
        for bad in (["stage"], ["=x"], [""]):
            with self.assertRaises(SystemExit):
                monitor_ci.parse_inputs(bad)
        urls = monitor_ci.build_urls("o/r", "tb520fu", "macos-kernel.yml")
        self.assertEqual(urls["dispatch"], "https://api.github.com/repos/o/r/actions/workflows/macos-kernel.yml/dispatches")
        self.assertIn("branch=tb520fu", urls["runs"])
        self.assertIn("{run_id}", urls["cancel"])

    def test_dry_run_is_offline(self):
        out = io.StringIO()
        with mock.patch.object(monitor_ci, "resolve_token", side_effect=AssertionError("token lookup")), \
                mock.patch.object(monitor_ci.urllib.request, "urlopen", side_effect=AssertionError("network")), \
                contextlib.redirect_stdout(out):
            code = monitor_ci.main(["--dry-run", "--input", "stage=prelink"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        config = json.loads(text[: text.index("\nDRY RUN")])
        self.assertEqual(config["inputs"], {"stage": "prelink"})
        self.assertEqual(config["repo"], monitor_ci.DEFAULT_REPO)
        self.assertEqual(config["dispatch_body"], {"ref": "tb520fu", "inputs": {"stage": "prelink"}})
        self.assertNotIn("DRY", config)
        with self.assertRaises(SystemExit):
            monitor_ci.parse_args(["--input", "bad"])

    def test_token_resolution_env_first_and_gcm_missing(self):
        with mock.patch.dict(os.environ, {"GH_TOKEN": " env-token ", "GITHUB_TOKEN": ""}):
            self.assertEqual(monitor_ci.resolve_token(None), "env-token")
            with mock.patch.dict(os.environ, {"GH_TOKEN": ""}, clear=False):
                os.environ.pop("GH_TOKEN", None)
                with self.assertRaises(SystemExit):
                    monitor_ci.resolve_token("definitely-missing-gcm-binary")

    def test_logger_redacts_secret(self):
        log = monitor_ci.make_logger(None)
        log.secret[0] = "s3cr3t"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            log("token s3cr3t shown")
        self.assertNotIn("s3cr3t", out.getvalue())
        self.assertIn("***", out.getvalue())


class FakeClient:
    """Scripted GitHub client: dispatch 1 queues forever, dispatch 2 succeeds."""

    def __init__(self, out_dir: Path):
        self.out_dir = out_dir
        self.runs: dict[int, dict] = {}
        self.dispatches = 0
        self.cancels: list[int] = []

    def _now(self, delta: float) -> str:
        from datetime import datetime, timedelta, timezone
        return (datetime.now(timezone.utc) - timedelta(seconds=delta)).isoformat()

    def api(self, path, method="GET", body=None):
        if path.endswith("/dispatches"):
            self.dispatches += 1
            if self.dispatches == 1:
                run = {"id": 101, "run_number": 1, "status": "queued", "created_at": self._now(600), "head_sha": "abcdef0123"}
            else:
                run = {"id": 102, "run_number": 2, "status": "completed", "conclusion": "success",
                       "created_at": self._now(5), "head_sha": "abcdef0123"}
            self.runs[run["id"]] = run
            return 204, None
        if path.endswith("/cancel"):
            run_id = int(path.split("/")[-2])
            self.cancels.append(run_id)
            self.runs[run_id].update(status="completed", conclusion="cancelled")
            return 202, None
        if "/runs" in path and "?" in path:
            return 200, {"workflow_runs": list(self.runs.values())}
        if path.endswith("/jobs"):
            return 200, {"jobs": [{"name": "kernel", "status": "queued", "steps": []}]}
        if path.endswith("/artifacts"):
            return 200, {"artifacts": [{"id": 7, "name": "tb710fu-prelink-102", "size_in_bytes": 100, "expired": False}]}
        run_id = int(path.split("/")[-1])
        return 200, self.runs.get(run_id)

    def download_artifact(self, artifact_id, out_path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out_path, "w") as zf:
            zf.writestr("kernel/kernel.macho", b"macho")
        return out_path.stat().st_size


class MonitorStateMachineTests(unittest.TestCase):
    def test_queue_timeout_redispatch_and_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = monitor_ci.parse_args(["--poll", "0", "--queue-limit", "60", "--expected-sha", "abcdef01", "--out-dir", tmp])
            log_lines = []
            mon = monitor_ci.Monitor(args, "token-not-logged", log_lines.append)
            fake = FakeClient(Path(tmp))
            mon.client = fake
            with mock.patch.object(monitor_ci.time, "sleep"):
                code = mon.run()
            self.assertEqual(code, 0)
            self.assertEqual(fake.cancels, [101])
            self.assertEqual(fake.dispatches, 2)
            self.assertTrue((Path(tmp) / "tb710fu-prelink-102.zip").is_file())
            self.assertTrue(any(line.startswith("RESULT_ARTIFACT=") for line in log_lines))
            self.assertNotIn("token-not-logged", "\n".join(log_lines))

    def test_expected_sha_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = monitor_ci.parse_args(["--poll", "0", "--expected-sha", "ffffffff", "--out-dir", tmp])
            mon = monitor_ci.Monitor(args, "t", lambda _m: None)
            fake = FakeClient(Path(tmp))
            fake.runs[102] = {"id": 102, "run_number": 2, "status": "completed", "conclusion": "success",
                              "created_at": fake._now(5), "head_sha": "abcdef0123"}
            mon.client = fake
            with mock.patch.object(monitor_ci.time, "sleep"):
                code = mon._finish(fake.runs[102], None)
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
