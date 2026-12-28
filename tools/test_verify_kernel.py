"""Host regression tests for the TB710FU kernel verifier and the 0022 audio HAL mount patch."""
import hashlib
from pathlib import Path
import struct
import sys
import unittest

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import verify_kernel

PATCH = ROOT / 'patches/xnu/core/0022-tb710fu-audio-hal-mount.patch'
NATIVE_HEADER = struct.pack('<8I', 0xfeedfacf, 0x100000c, 2, 2, 0, 0, 0, 0)
ALL_MARKERS = b'\0/private/var/ngpu/audio\0/Library/Audio/Plug-Ins/HAL\0'
SOURCE_ONLY = b'\0/private/var/ngpu/audio\0'
POINT_ONLY = b'\0/Library/Audio/Plug-Ins/HAL\0'


def native_image(body=ALL_MARKERS):
    return NATIVE_HEADER + body


def native_report(data):
    digest = hashlib.sha256(data).hexdigest()
    return {'mode': 'native-only', 'prelink_skipped': True, 'native_sha256': digest, 'candidate_sha256': digest}


def fileset_image(body=ALL_MARKERS):
    identifier = b'com.apple.kernel\0'
    size = (32 + len(identifier) + 7) & ~7
    native_offset = 32 + size
    command = struct.pack('<II', 0x80000035, size) + struct.pack('<QQII', 0, native_offset, 32, 0) + identifier
    command += bytes(size - len(command))
    header = struct.pack('<8I', 0xfeedfacf, 0x100000c, 2, 12, 1, size, 0, 0)
    return header + command + NATIVE_HEADER + body


def fileset_report(data):
    return {'format': 'MH_FILESET', 'mapping_complete': True, 'candidate_written': True,
            'allow_missing': False, 'missing': {}, 'stubbed': {}, 'stub_symbol': None,
            'candidate_bytes': len(data), 'candidate_sha256': hashlib.sha256(data).hexdigest(),
            'inputs': {'kernelcache_sha256': verify_kernel.LOCK['kernelcache_sha256']}, 'closure': []}


def patch_hunks(text):
    hunks = []
    for line in text.splitlines():
        if line.startswith('@@ '):
            hunks.append((line, []))
        elif hunks:
            hunks[-1][1].append(line)
    return hunks


class KernelAudioHalMarkerTests(unittest.TestCase):
    def test_native_image_with_both_markers_passes(self):
        data = native_image()
        checked = verify_kernel.verify_image(data, 'native-only', native_report(data))
        self.assertEqual(checked['stage'], 'native-only')

    def test_prelinked_image_with_both_markers_passes(self):
        data = fileset_image()
        checked = verify_kernel.verify_image(data, 'prelinked', fileset_report(data))
        self.assertEqual(checked['stage'], 'prelinked')

    def test_missing_mount_source_is_rejected(self):
        data = native_image(POINT_ONLY)
        with self.assertRaisesRegex(ValueError, '/private/var/ngpu/audio'):
            verify_kernel.verify_image(data, 'native-only', native_report(data))

    def test_missing_mount_point_is_rejected(self):
        data = fileset_image(SOURCE_ONLY)
        with self.assertRaisesRegex(ValueError, '/Library/Audio/Plug-Ins/HAL'):
            verify_kernel.verify_image(data, 'prelinked', fileset_report(data))


class AudioHalPatchTests(unittest.TestCase):
    def test_0022_mounts_audio_inside_the_macos_gpu_addon_hook(self):
        hunks = patch_hunks(PATCH.read_text(encoding='utf-8'))
        macos = [added for header, lines in hunks if header.endswith('native_owner_macos_gpu_addon(proc_t p, user_addr_t scratch)')
                 for added in lines if added.startswith('+')]
        self.assertTrue(macos, '0022 has no hunk in native_owner_macos_gpu_addon')
        body = '\n'.join(macos)
        self.assertIn('native_gpu_addon_mount(p, scratch, 0xa00, audio_source', body)
        self.assertIn('native_gpu_addon_parents(p, scratch, "/Library/Audio/Plug-Ins/HAL/.keep")', body)
        for marker in verify_kernel.AUDIO_HAL_MARKERS:
            self.assertIn('"%s"' % marker.decode(), body)


if __name__ == '__main__':
    unittest.main()
