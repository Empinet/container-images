import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest


class DiscourseBuildTest(unittest.TestCase):
    def test_build_uses_only_disposable_data_and_cleans_it_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(__file__).parent
            build = Path(directory) / 'build'
            upstream = build / '.runtime/discourse_docker'
            (upstream / '.git').mkdir(parents=True)
            (upstream / 'containers').mkdir()
            (upstream / 'launcher').write_text('#!/bin/sh\nexit 31\n')
            (upstream / 'launcher').chmod(0o755)
            for filename in ('build.sh', 'standalone.yml'):
                shutil.copyfile(source / filename, build / filename)
            trace = Path(directory) / 'trace'
            docker = Path(directory) / 'docker'
            docker.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$TRACE"
case "$*" in
  'volume create empinet-discourse-build-'*) exit 0 ;;
  'volume rm empinet-discourse-build-'*) exit 0 ;;
  *) exit 31 ;;
esac
''')
            git = Path(directory) / 'git'
            git.write_text('#!/bin/sh\nexit 0\n')
            docker.chmod(0o755)
            git.chmod(0o755)
            result = subprocess.run(
                ['bash', str(build / 'build.sh')],
                env={**os.environ, 'PATH': directory + os.pathsep + os.environ['PATH'], 'TRACE': str(trace)},
                capture_output=True, text=True,
            )
            operations = trace.read_text().splitlines()
            configuration = (upstream / 'containers/discourse-build.yml').read_text()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('host: ' + operations[0].removeprefix('volume create '), configuration)
        self.assertTrue(operations[0].startswith('volume create empinet-discourse-build-'))
        self.assertEqual(operations[-1], operations[0].replace('volume create ', 'volume rm ', 1))
        self.assertFalse(any('compose' in operation or 'empinet-discourse-data' in operation for operation in operations))


if __name__ == '__main__':
    unittest.main()
