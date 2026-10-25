# Container Images

PHP images based on [ServerSideUp](https://serversideup.net/open-source/docker-php/).

| Image | Tags | Upstream |
| --- | --- | --- |
| `ghcr.io/empinet/php-cli` | `8.4`, `8.5` | `serversideup/php:<version>-cli` |
| `ghcr.io/empinet/php-web` | `8.4`, `8.5` | `serversideup/php:<version>-fpm-nginx` |
| `ghcr.io/empinet/php-franken` | `8.4`, `8.5` | `serversideup/php:<version>-frankenphp-trixie` |

All images support `linux/amd64` and `linux/arm64` (including Apple Silicon). Docker selects the matching architecture automatically.

Each published build also has a `<version>-build-<run-id>-<attempt>` tag.

```sh
docker run --rm ghcr.io/empinet/php-cli:8.5 php -v
```

Weekly builds skip unchanged upstream images. Pushes, pull requests, and manual runs build all images.
