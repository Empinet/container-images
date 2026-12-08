"""Publication regressions without registry calls or credentials."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class PublishTest(unittest.TestCase):
    def publish(self, mode):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'discourse').mkdir()
            for filename in ('publish.sh', 'VERSION'):
                shutil.copyfile(Path(__file__).with_name(filename), root / 'discourse' / filename)
            trace = root / 'trace'
            docker = root / 'docker'
            docker.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$TRACE"
case "$1" in
  load|push|image)
    [ "$MODE" != failed_arch ] || [ "$1" != push ] || exit 1
    exit 0 ;;
esac
[ "$1 $2" = 'buildx imagetools' ] || exit 99
[ "$3" != create ] || exit 0
if [ "$5" = --raw ]; then
  if [ "$MODE" = bad_manifest ]; then
    echo '{"manifests":[{"platform":{"os":"linux","architecture":"amd64"}}]}'
    exit 0
  fi
  echo '{"manifests":[{"platform":{"os":"linux","architecture":"amd64"}},{"platform":{"os":"linux","architecture":"arm64"}}]}'
  exit 0
fi
case "$4" in
  *:build-*) label=current ;;
  *)
    case "$MODE" in
      missing) echo 'manifest unknown' >&2; exit 1 ;;
      not_found) echo "ERROR: $4: not found" >&2; exit 1 ;;
      dns_failure) echo 'lookup ghcr.io: host not found' >&2; exit 1 ;;
      other_reference) echo 'ERROR: ghcr.io/empinet/other:tag: not found' >&2; exit 1 ;;
      outage) echo 'registry unavailable' >&2; exit 1 ;;
      denied) echo 'denied' >&2; exit 1 ;;
      changed) label=old ;;
      *) label=current ;;
    esac ;;
esac
arm_label="$label"
case "$4" in *:build-*) ;; *) [ "$MODE" != arm_changed ] || arm_label=old ;; esac
printf '{"linux/amd64":{"config":{"Labels":{"io.empinet.discourse-source":"%s"}}},"linux/arm64":{"config":{"Labels":{"io.empinet.discourse-source":"%s"}}}}\\n' "$label" "$arm_label"
''')
            docker.chmod(0o755)
            result = subprocess.run(['bash', str(root / 'discourse/publish.sh')], text=True, capture_output=True,
                                    env={**os.environ, 'PATH': directory + os.pathsep + os.environ['PATH'],
                                         'TRACE': str(trace), 'MODE': mode, 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1'})
            return result, trace.read_text().splitlines()

    def test_first_release_combines_tested_architectures_before_promotion(self):
        for mode in ('missing', 'not_found'):
            with self.subTest(mode=mode):
                result, trace = self.publish(mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                release = 'buildx imagetools create --tag ghcr.io/empinet/discourse:2026.11.0-1 ghcr.io/empinet/discourse:build-123-1'
                self.assertIn(release, trace)
                self.assertLess(trace.index('push ghcr.io/empinet/discourse:build-123-1-arm64'), trace.index(release))

    def test_unchanged_release_is_not_overwritten(self):
        result, trace = self.publish('same')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any('create --tag ghcr.io/empinet/discourse:2026.' in line for line in trace))

    def test_failures_never_promote_release(self):
        for mode in ('changed', 'arm_changed', 'outage', 'denied', 'failed_arch', 'bad_manifest', 'dns_failure', 'other_reference'):
            with self.subTest(mode=mode):
                result, trace = self.publish(mode)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any('create --tag ghcr.io/empinet/discourse:2026.' in line for line in trace))


if __name__ == '__main__':
    unittest.main()
