"""Tests of the CI reuse keys: stable for the same inputs, different as soon as one input changes."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('ci_keys', Path(__file__).with_name('ci_keys.py'))
ci_keys = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci_keys)

WORKFLOW = """name: release
env:
  RUSTUP_TOOLCHAIN: 1.99.1
jobs:
  linux-binaries:
    runs-on: ubuntu-24.04
    steps:
      - run: cargo build --release
  windows-binaries:
    runs-on: windows-2025
    steps:
      - run: cargo build --release
  linux-packages:
    runs-on: ubuntu-24.04
    steps:
      - run: bash infra/release/build-linux-desktop.sh
  windows-installer:
    runs-on: windows-2025
    steps:
      - run: npm run build
"""


def objects(**changed):
    base = {path: f'obj-{path}' for spec in ci_keys.SPECS.values() for path in spec['paths']}
    base.update(changed)
    return base.__getitem__


def texts(release=WORKFLOW):
    real = {name: ci_keys.workflow_text(name) for name in ('tests.yml', 'governance.yml')}
    real['release.yml'] = release
    return real.__getitem__


def key_of(name, git=None, release=WORKFLOW, channel='dev', head='h1'):
    return ci_keys.key(ci_keys.inputs(name, git or objects(), texts(release), channel, head))


class JobBlock(unittest.TestCase):
    def test_a_job_stops_at_the_next_job(self):
        block = ci_keys.job_block(WORKFLOW, 'linux-binaries')
        self.assertIn('ubuntu-24.04', block)
        self.assertNotIn('windows-2025', block)

    def test_a_missing_job_is_an_error(self):
        with self.assertRaises(KeyError):
            ci_keys.job_block(WORKFLOW, 'deploy')

    def test_every_job_named_in_the_specs_exists(self):
        for spec in ci_keys.SPECS.values():
            for workflow, job in spec['jobs']:
                ci_keys.job_block(ci_keys.workflow_text(workflow), job)


class Keys(unittest.TestCase):
    def test_the_same_inputs_give_the_same_key(self):
        for name in ci_keys.SPECS:
            self.assertEqual(key_of(name), key_of(name), name)

    def test_a_pinned_component_changes_only_the_keys_that_read_it(self):
        moved = objects(**{'apps/web': 'other'})
        self.assertNotEqual(key_of('web-test'), key_of('web-test', git=moved))
        self.assertNotEqual(key_of('functional'), key_of('functional', git=moved))
        self.assertEqual(key_of('network-test'), key_of('network-test', git=moved))
        self.assertEqual(key_of('bin-linux', head='h1'), key_of('bin-linux', git=moved, head='h1'))

    def test_the_job_text_and_the_toolchain_are_inputs(self):
        edited = WORKFLOW.replace('cargo build --release\n  windows', 'cargo build --release --locked\n  windows')
        self.assertNotEqual(key_of('bin-linux'), key_of('bin-linux', release=edited))
        self.assertEqual(key_of('bin-windows'), key_of('bin-windows', release=edited))
        newer = WORKFLOW.replace('1.99.1', '1.100.0')
        self.assertNotEqual(key_of('bin-windows'), key_of('bin-windows', release=newer))

    def test_the_channel_matters_only_for_packages(self):
        self.assertNotEqual(key_of('pkg-linux', channel='dev'), key_of('pkg-linux', channel='prod'))
        self.assertEqual(key_of('bin-linux', channel='dev'), key_of('bin-linux', channel='prod'))

    def test_a_compiled_distribution_commit_makes_every_v1_commit_a_new_build(self):
        compiled = WORKFLOW.replace('env:\n', 'env:\n  SIL_DISTRIBUTION_COMMIT: ${{ github.sha }}\n')
        self.assertNotEqual(key_of('bin-linux', release=compiled, head='h1'),
                            key_of('bin-linux', release=compiled, head='h2'))
        self.assertEqual(key_of('bin-linux', head='h1'), key_of('bin-linux', head='h2'))
        self.assertEqual(key_of('network-test', release=compiled, head='h1'),
                         key_of('network-test', release=compiled, head='h2'))


if __name__ == '__main__':
    unittest.main()
