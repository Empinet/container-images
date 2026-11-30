"""Exercise the deployable image using only disposable data."""
import subprocess
import sys
import time
import uuid


def docker(*args, check=True):
    return subprocess.run(['docker', *args], text=True, capture_output=True, check=check)


def verify(image):
    name = 'discourse-image-test-' + uuid.uuid4().hex[:12]
    volume = name + '-data'
    docker('volume', 'create', volume)
    try:
        docker('run', '-d', '--name', name, '--shm-size=512m', '--memory=3g',
               '-v', volume + ':/shared',
               '-e', 'DISCOURSE_HOSTNAME=forum.example.test',
               '-e', 'DISCOURSE_FORCE_HTTPS=false',
               '-e', 'DISCOURSE_SKIP_EMAIL_SETUP=1',
               image)

        def ready():
            for _ in range(180):
                if docker('exec', name, 'curl', '--fail', '--silent',
                          'http://127.0.0.1/srv/status', check=False).returncode == 0:
                    return
                if docker('inspect', '-f', '{{.State.Running}}', name).stdout.strip() != 'true':
                    break
                time.sleep(5)
            raise AssertionError('Image did not become ready:\n' + docker('logs', '--tail', '80', name).stdout)

        def rails(code):
            return docker('exec', name, 'rails', 'runner', code).stdout.strip()

        ready()
        listeners = docker('exec', name, 'ss', '-lntH').stdout.splitlines()
        for port in (5432, 6379):
            addresses = {line.split()[3] for line in listeners if line.split()[3].endswith(':' + str(port))}
            assert addresses == {'127.0.0.1:' + str(port)}, (port, addresses)
        rails('raise "Unexpected SSO default" if SiteSetting.enable_discourse_connect; raise "Local login disabled" unless SiteSetting.enable_local_logins')
        rails('Group.create!(name: "image_smoke_retained")')
        docker('exec', name, 'bash', '-ec', 'echo retained > /shared/uploads/image-smoke.txt')
        docker('stop', '--time', '120', name)
        docker('rm', name)
        # Recreate from the image, not just restart the old writable container layer.
        docker('run', '-d', '--name', name, '--shm-size=512m', '--memory=3g',
               '-v', volume + ':/shared',
               '-e', 'DISCOURSE_HOSTNAME=forum.example.test',
               '-e', 'DISCOURSE_FORCE_HTTPS=false',
               '-e', 'DISCOURSE_SKIP_EMAIL_SETUP=1',
               image)
        ready()
        rails('raise "Lost database record" unless Group.exists?(name: "image_smoke_retained")')
        assert docker('exec', name, 'cat', '/shared/uploads/image-smoke.txt').stdout.strip() == 'retained'
        print('PASS: empty-volume initialization, HTTP readiness, recreation, retained database and uploads', flush=True)
        docker('stop', '--time', '120', name)
        docker('rm', name)
        rejected = docker('run', '--rm', image, check=False)
        assert rejected.returncode != 0 and 'Missing forum hostname' in rejected.stderr
        docker('run', '--rm', '-v', volume + ':/shared', '--entrypoint', 'bash', image,
               '-ec', 'echo 17 > /shared/postgres_data/PG_VERSION')
        rejected = docker('run', '--rm', '-v', volume + ':/shared',
                          '-e', 'DISCOURSE_HOSTNAME=forum.example.test', image, check=False)
        assert rejected.returncode != 0 and 'Unsupported PostgreSQL data version' in rejected.stderr
        print('PASS: missing-hostname and incompatible-database refusals', flush=True)
    finally:
        docker('rm', '-f', name, check=False)
        docker('volume', 'rm', volume)


if __name__ == '__main__':
    verify(sys.argv[1] if len(sys.argv) > 1 else 'empinet-discourse:local')
