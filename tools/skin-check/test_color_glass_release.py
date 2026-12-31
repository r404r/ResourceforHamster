#!/usr/bin/env python3
"""Exercise the release shell with isolated build commands and real step outputs."""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / '.github/workflows/cskin_release.yml'


def outputs(path):
    result = {}
    lines = iter(path.read_text().splitlines())
    for line in lines:
        if '<<' in line:
            key, marker = line.split('<<', 1)
            value = []
            for item in lines:
                if item == marker:
                    break
                value.append(item)
            result[key] = '\n'.join(value).strip()
        elif '=' in line:
            key, value = line.split('=', 1)
            result[key] = value
    return result


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps = yaml.safe_load(WORKFLOW.read_text())['jobs']['build-and-release']['steps']
        cls.package = next(s for s in cls.steps if s.get('id') == 'color_glass_dir')
        cls.combine = next(s for s in cls.steps if s.get('id') == 'all_files')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / 'output'
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        stub = self.bin / 'python3'
        stub.write_text('#!' + sys.executable + '\n' + textwrap.dedent("""
            import json
            import os
            import sys
            from pathlib import Path
            args = sys.argv[1:]
            with open(os.environ['BUILD_CALLS'], 'a') as log:
                log.write(json.dumps(args) + '\\n')
            if os.environ.get('FAIL_CHECK') and args[0].endswith('check_color_glass.py'):
                sys.exit(1)
            if '--package' in args:
                profile = args[args.index('--profile') + 1]
                mode = args[args.index('--mode') + 1]
                if os.environ.get('FAIL_BUILD') == profile + ':' + mode:
                    sys.exit(1)
                Path(args[args.index('--package') + 1]).write_bytes(b'package fixture')
        """))
        stub.chmod(0o755)
        self.env = os.environ | {
            'PATH': str(self.bin) + os.pathsep + os.environ['PATH'],
            'RUNNER_TEMP': str(self.root), 'GITHUB_OUTPUT': str(self.output),
            'BUILD_CALLS': str(self.root / 'calls'), 'TAG_NAME': 'v-test', 'PREV_TAG': '',
            'FAIL_CHECK': '', 'FAIL_BUILD': '',
        }

    def run_step(self, step, env=None, cwd=REPO):
        self.output.write_text('')
        completed = subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', step['run']],
                                   cwd=cwd, env=self.env | (env or {}), capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return outputs(self.output)

    def calls(self):
        path = Path(self.env['BUILD_CALLS'])
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_four_assets_and_explicit_profiles(self):
        result = self.run_step(self.package)
        self.assertEqual(result['check_status'], 'passed')
        names = [Path(p).name for p in result['packaged_files'].splitlines()]
        self.assertEqual(names, [f'color-glass-{p}{suffix}_v-test.cskin'
                                 for p in ('tinted', 'neutral') for suffix in ('', '-src')])
        self.assertEqual(len(result['packaged_notes'].splitlines()), 4)
        for path in result['packaged_files'].splitlines():
            self.assertTrue(Path(path).is_file())
            self.assertIn('`' + Path(path).name + '`', result['packaged_notes'])
        self.assertEqual(len(self.calls()), 5)
        for args, (profile, mode) in zip(self.calls()[1:], [
                (p, m) for p in ('tinted', 'neutral') for m in ('prerendered', 'source')]):
            self.assertEqual(args[args.index('--profile') + 1], profile)
            self.assertEqual(args[args.index('--mode') + 1], mode)
            self.assertEqual(Path(args[1]).name, 'color-glass-' + profile)

    def test_unchanged_skips_all_builds(self):
        result = self.run_step(self.package, {'PREV_TAG': 'HEAD'})
        self.assertEqual(result['check_status'], 'skipped')
        self.assertEqual(result['packaged_files'], '')
        self.assertEqual(result['packaged_notes'], '')
        self.assertEqual(self.calls(), [])

    def test_failed_check_withholds_all_assets(self):
        result = self.run_step(self.package, {'FAIL_CHECK': '1'})
        self.assertEqual(result['check_status'], 'failed')
        self.assertEqual(result['packaged_files'], '')
        self.assertEqual(result['packaged_notes'], '')
        self.assertEqual(len(self.calls()), 1)

    def test_failure_in_last_build_withholds_partial_assets(self):
        result = self.run_step(self.package, {'FAIL_BUILD': 'neutral:source'})
        self.assertEqual(result['check_status'], 'failed')
        self.assertEqual(result['packaged_files'], '')
        self.assertEqual(result['packaged_notes'], '')
        self.assertEqual(len(self.calls()), 5)

    def test_unsafe_asset_name_withholds_assets(self):
        result = self.run_step(self.package, {'TAG_NAME': 'bad/name'})
        self.assertEqual(result['check_status'], 'failed')
        self.assertEqual(result['packaged_files'], '')
        self.assertEqual(result['packaged_notes'], '')
        self.assertEqual(len(self.calls()), 1)

    def test_glass_only_mixed_and_empty_release_summary(self):
        glass = self.run_step(self.package)
        base_env = {key: '' for key in self.combine['env']}
        for with_glass, with_old in ((True, False), (True, True), (False, False)):
            with self.subTest(glass=with_glass, old=with_old):
                env = base_env | {
                    'FILES_COLOR_GLASS': glass['packaged_files'] if with_glass else '',
                    'NOTES_COLOR_GLASS': glass['packaged_notes'] if with_glass else '',
                    'FILES_COLOR_BOX': 'old.cskin' if with_old else '',
                    'NOTES_COLOR_BOX': '- old' if with_old else '',
                }
                result = self.run_step(self.combine, env, cwd=self.root)
                self.assertEqual(len(result['files'].splitlines()), 4 * with_glass + with_old)
                self.assertEqual(len(result['notes'].splitlines()), 4 * with_glass + with_old)
                self.assertRegex(result['build_date'], r'^\d{4}-\d{2}-\d{2}$')
        release = next(s for s in self.steps if s['name'] == 'Create Release')
        no_files = next(s for s in self.steps if s['name'] == 'No files to release')
        self.assertEqual(release['if'], "steps.all_files.outputs.files != ''")
        self.assertEqual(no_files['if'], "steps.all_files.outputs.files == ''")
        self.assertIn('steps.all_files.outputs.build_date', release['with']['body'])
        self.assertIn('steps.prev.outputs.prev_tag', release['with']['body'])
        self.assertEqual(sum('action-gh-release@' in s.get('uses', '') for s in self.steps), 1)


if __name__ == '__main__':
    unittest.main()
