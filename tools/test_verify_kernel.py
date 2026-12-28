"""Host regression tests for the TB710FU kernel verifier and the 0022 audio HAL mount patch."""
import hashlib
from pathlib import Path
import re
import struct
import sys
import unittest

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import package_source_storage
import verify_kernel

PATCH = ROOT / 'patches/xnu/core/0022-tb710fu-audio-hal-mount.patch'
NATIVE_HEADER = struct.pack('<8I', 0xfeedfacf, 0x100000c, 2, 2, 0, 0, 0, 0)
ALL_MARKERS = b'\0/private/var/ngpu/audio\0/Library/Audio/Plug-Ins/HAL\0'
SOURCE_ONLY = b'\0/private/var/ngpu/audio\0'
POINT_ONLY = b'\0/Library/Audio/Plug-Ins/HAL\0'
NO_MARKERS = b'\0tb710fu-legacy-kernel\0'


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


def prelink_fixture(body):
    data = fileset_image(body)
    official = fileset_report(data)
    official.update({
        'inputs': {'native_sha256': 'ab' * 32, 'kernelcache_sha256': verify_kernel.LOCK['kernelcache_sha256']},
        'closure': ['com.apple.iokit.IOStorageFamily', 'com.apple.filesystems.apfs'],
        'early_security_init': {'com.apple.kernel': '0x1234'},
        'matcher_version': 'matcher-1', 'matcher_signature': 'signature-1',
    })
    pairing = {'method': 'symbol-names', 'inputs': official['inputs'], 'matcher_version': 'matcher-1',
               'matcher_signature': 'signature-1', 'conflicts': [], 'stats': {'conflicts': {}}}
    build = {'stage': 'prelinked', 'profile': verify_kernel.LOCK['os_profile'],
             'source_commit': verify_kernel.LOCK['unixnu']['commit'], 'prelink_skipped': False,
             'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    integration = {'native_kernel_sha256': official['inputs']['native_sha256']}
    profile = {'kernel': {'prelink': {'roots': [], 'early_security_init': 'com.apple.kernel=0x1234'}}}
    return data, official, pairing, build, integration, profile


def patch_hunks(text):
    hunks = []
    for line in text.splitlines():
        if line.startswith('@@ '):
            hunks.append((line, []))
        elif hunks:
            hunks[-1][1].append(line)
    return hunks


class KernelAudioHalMarkerTests(unittest.TestCase):
    def test_default_verification_keeps_legacy_images_passing(self):
        data = native_image(NO_MARKERS)
        checked = verify_kernel.verify_image(data, 'native-only', native_report(data))
        self.assertEqual(checked['stage'], 'native-only')
        data = fileset_image(NO_MARKERS)
        checked = verify_kernel.verify_image(data, 'prelinked', fileset_report(data))
        self.assertEqual(checked['stage'], 'prelinked')

    def test_native_image_with_both_markers_passes_when_required(self):
        data = native_image()
        checked = verify_kernel.verify_image(data, 'native-only', native_report(data), require_audio_hal=True)
        self.assertEqual(checked['stage'], 'native-only')

    def test_prelinked_image_with_both_markers_passes_when_required(self):
        data = fileset_image()
        checked = verify_kernel.verify_image(data, 'prelinked', fileset_report(data), require_audio_hal=True)
        self.assertEqual(checked['stage'], 'prelinked')

    def test_missing_mount_source_is_rejected_when_required(self):
        data = native_image(POINT_ONLY)
        with self.assertRaisesRegex(ValueError, '/private/var/ngpu/audio'):
            verify_kernel.verify_image(data, 'native-only', native_report(data), require_audio_hal=True)

    def test_missing_mount_point_is_rejected_when_required(self):
        data = fileset_image(SOURCE_ONLY)
        with self.assertRaisesRegex(ValueError, '/Library/Audio/Plug-Ins/HAL'):
            verify_kernel.verify_image(data, 'prelinked', fileset_report(data), require_audio_hal=True)


class NewBuildGateTests(unittest.TestCase):
    def test_only_new_build_paths_require_the_audio_markers(self):
        for legacy in ('tools/verify/tb520fu/build_early.py', 'tools/verify_kernel.py'):
            self.assertNotIn('require_audio_hal=True', (ROOT / legacy).read_text(encoding='utf-8'), legacy)
        self.assertIn('require_audio_hal=True', (TOOLS / 'ci_kernel.py').read_text(encoding='utf-8'))
        self.assertIn('require_audio_hal_markers(data)', (TOOLS / 'package_source_storage.py').read_text(encoding='utf-8'))

    def test_verify_prelink_accepts_marked_kernel_and_rejects_unmarked_kernel(self):
        checked = package_source_storage.verify_prelink(*prelink_fixture(ALL_MARKERS))
        self.assertEqual(checked['stage'], 'prelinked')
        with self.assertRaisesRegex(ValueError, 'audio HAL mount strings'):
            package_source_storage.verify_prelink(*prelink_fixture(NO_MARKERS))


class AudioHalPatchTests(unittest.TestCase):
    def test_0022_mounts_audio_inside_the_macos_gpu_addon_hook(self):
        hunks = patch_hunks(PATCH.read_text(encoding='utf-8'))
        macos = [added for header, lines in hunks if header.endswith('native_owner_macos_gpu_addon(proc_t p, user_addr_t scratch)')
                 for added in lines if added.startswith('+')]
        self.assertTrue(macos, '0022 has no hunk in native_owner_macos_gpu_addon')
        body = '\n'.join(macos)
        self.assertIn('native_gpu_addon_mount(p, scratch, 0xa00, audio_source', body)
        self.assertIn('native_gpu_addon_parents(p, scratch, "/Library/Audio/Plug-Ins/HAL/.keep")', body)
        self.assertIn('printf("owner Data: audio HAL %s over %s stage %d, status %d\\n"', body)
        for marker in verify_kernel.AUDIO_HAL_MARKERS:
            self.assertIn('"%s"' % marker.decode(), body)

    def test_0022_hunks_are_well_formed_and_anchored(self):
        text = PATCH.read_text(encoding='utf-8')
        hunks = patch_hunks(text)
        self.assertEqual(len(hunks), 2)
        header_re = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$')
        for header, lines in hunks:
            match = header_re.match(header)
            self.assertIsNotNone(match, header)
            old_count = sum(1 for line in lines if line.startswith((' ', '-')) and not line.startswith('---'))
            new_count = sum(1 for line in lines if line.startswith((' ', '+')) and not line.startswith('+++'))
            self.assertEqual(old_count, int(match.group(2) or 1), header)
            self.assertEqual(new_count, int(match.group(4) or 1), header)
        macos_header, macos_lines = hunks[1]
        self.assertTrue(macos_header.endswith('native_owner_macos_gpu_addon(proc_t p, user_addr_t scratch)'))
        self.assertIn(' \tnative_gpu_addon_install(p, scratch);', macos_lines)
        self.assertTrue(any("The plugin is a file of the Data volume's /Library/GPUBundles" in line for line in macos_lines))
        self.assertIn('native_gpu_addon_prepare(proc_t p, user_addr_t scratch)', hunks[0][0])


if __name__ == '__main__':
    unittest.main()
