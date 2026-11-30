# Container Images

Reusable PHP images based on [ServerSideUp](https://serversideup.net/open-source/docker-php/) and an all-in-one [Discourse](https://github.com/discourse/discourse_docker) image.

| Image | Tags | Upstream |
| --- | --- | --- |
| `ghcr.io/empinet/php-cli` | `8.4`, `8.5` | `serversideup/php:<version>-cli` |
| `ghcr.io/empinet/php-web` | `8.4`, `8.5` | `serversideup/php:<version>-fpm-nginx` |
| `ghcr.io/empinet/discourse` | `2026.11.0-1` | Discourse `v2026.11.0`, pinned official Docker templates |
| `ghcr.io/empinet/php-franken` | `8.4`, `8.5` | `serversideup/php:<version>-frankenphp-trixie` |

All images support `linux/amd64` and `linux/arm64` (including Apple Silicon). Docker selects the matching architecture automatically.

Each published PHP build also has a `<version>-build-<run-id>-<attempt>` tag.

```sh
docker run --rm ghcr.io/empinet/php-cli:8.5 php -v
```

Weekly PHP builds skip unchanged upstream images. PHP pushes, pull requests, and manual runs build all PHP images.

## Discourse

The `discourse/` directory prepares a generic Discourse + PostgreSQL 18 + Redis image. It is a community-maintained derivative of the official templates, not an official Discourse image. It contains no application integration, branding, credentials or user data. Local logins use Discourse defaults; DiscourseConnect is optional runtime configuration. Both databases bind only to loopback; expose only HTTP through your reverse proxy.

Example Compose service (replace example values and supply your mail credentials privately):

```yaml
services:
  forum:
    image: ghcr.io/empinet/discourse:2026.11.0-1
    restart: unless-stopped
    shm_size: 512m
    mem_limit: 3g
    stop_grace_period: 120s
    ports: ["127.0.0.1:8080:80"]
    environment:
      DISCOURSE_HOSTNAME: forum.example.com
      DISCOURSE_DEVELOPER_EMAILS: owner@example.com
      DISCOURSE_SMTP_ADDRESS: smtp.example.com
      DISCOURSE_SMTP_PORT: '587'
      DISCOURSE_SMTP_USER_NAME: ${SMTP_USERNAME:?Set SMTP_USERNAME}
      DISCOURSE_SMTP_PASSWORD: ${SMTP_PASSWORD:?Set SMTP_PASSWORD}
      DISCOURSE_NOTIFICATION_EMAIL: forum@example.com
    volumes: [forum-data:/shared]
    healthcheck:
      test: [CMD-SHELL, 'curl --fail --silent --max-time 5 http://127.0.0.1/srv/status >/dev/null']
      interval: 15s
      timeout: 6s
      retries: 6
      start_period: 120s
volumes:
  forum-data:
```

Supply HTTPS through your reverse proxy and forward the original scheme. `DISCOURSE_HOSTNAME` is mandatory. Configure email/admin registration or another supported login provider and complete the normal Discourse setup wizard. No admin account, API key or SSO provider is created by this image. Standard `DISCOURSE_*` settings remain environment configuration; do not bake secrets into the image.

First boot initializes empty data; every replacement completes database migrations and asset preparation before starting HTTP and background jobs. `/shared` retains database data, uploads and backups. Allow several minutes for initialization. Keep one container per volume and preserve it during updates; never use `down -v` for retained data. Verify off-host backups before upgrades. PostgreSQL major changes require a separately reviewed migration: startup refuses a non-18 database, and an older image does not undo schema migrations.

### Building and releasing

From this repository root:

```sh
./discourse/build.sh
python3 -m unittest discover -s discourse -p 'test_*.py'
python3 discourse/test_image.py empinet-discourse:local
```

The build uses a pinned upstream revision/release and its own disposable volume; it does not read a deployment environment or mount forum data. Build artifacts stay under ignored `discourse/.runtime/`. The actual image test uses another disposable volume and checks empty-data startup without SSO, database listener isolation, container replacement with retained records/uploads, missing hostname and incompatible database refusal.

`Build Discourse image` uses standard GitHub-hosted runners in this public repository, executing the build and runtime tests natively on amd64 and arm64. PRs do not publish. Approved merges to `master` (or a manual run on `master`) publish only the saved tested pair through GHCR; there is no rebuild during publication. Unique `build-<run-id>-<attempt>` tags establish registry access before the version from `discourse/VERSION` is promoted. Changed image sources cannot overwrite an existing version; bump its numeric packaging revision when changing image sources, and update the upstream version deliberately for Discourse upgrades. This workflow has no scheduled automatic release.

Before the first consumer deployment, verify the workflow succeeded and the version is pullable on both architectures. New GHCR packages start private: make `ghcr.io/empinet/discourse` public in package settings for anonymous pulls, or configure a registry credential with package read access. A public source repository alone does not change package visibility. Publishing/deployment requires the owner's release approval; preparing a PR performs neither.
