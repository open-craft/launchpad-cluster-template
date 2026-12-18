# Docker Images

Open edX instances use container images for the LMS/CMS (openedx), MFEs, and other services. These images are built with Picasso and stored in a container registry (e.g. GHCR).

## Overview

- **Picasso** provides GitHub Actions workflows to build Docker images from the instance configuration and Tutor/Picasso setup.
- Image names and tags are typically set in the instance `config.yml` (e.g. `DOCKER_IMAGE_OPENEDX`, `MFE_DOCKER_IMAGE`) and automatically updated by Picasso after a build.
- Builds are **not** automatic on config change; they are triggered manually or by your automation (e.g. “Build Image” workflow in the cluster repo or the PR sandbox automation).

## Building Images in CI (preferred)

1. In the cluster repository, use the “Build Image” workflow.
2. Provide inputs such as instance name, service (`openedx`, `mfe`), branch, and Picasso version.
3. The workflow runs the Picasso build, pushes the image to the configured registry, and updates the image tag in the instance `config.yml`.

Ensure `LAUNCHPAD_DOCKER_REGISTRY_CREDENTIALS` is set in the environment so the cluster can pull private images.

## Building Images Locally

Although the preferred way is to build images using the GitHub Actions executors, for debugging purposes or local testing, sometimes local image building is necessary.

Behind the scenes, the GitHub Actions will execute the following:

1. Read `config.yml` / optional dynamic tag
2. `pip install tutor tutor-contrib-picasso`
3. `tutor picasso run-extra-commands` (commands listed in `PICASSO_EXTRA_COMMANDS` in the `config.yml`)
4. `tutor images build $SERVICE --no-cache`
5. `tutor images push $SERVICE`

The GitHub Actions-specific glue is GHCR login via GITHUB_TOKEN, dynamic-tag Python scripts, silent-error log scan, disk cleanup, BuildKit limits, and the config commit.

To build a service image locally, execute the following commands from within the cluster repo:

```shell
export TUTOR_ROOT="./instances/<instance-name>"
export TUTOR_VERSION=$(grep 'TUTOR_VERSION' "$TUTOR_ROOT/config.yml" | awk '{print $2}' | tr -d '"')

# ... activate a virtualenv ...

# Install dependencies
pip install "git+https://github.com/overhangio/tutor.git@$TUTOR_VERSION"
pip install "git+https://github.com/open-craft/tutor-contrib-picasso@kaustav/fix_tutor_main_compatibility"

# ... pip install every requirements listed in `PICASSO_EXTRA_COMMANDS` ...

# Enable tutor plugins and save the config
tutor plugins enable picasso
tutor config save

# Run the extra commands defined in config.yml `PICASSO_EXTRA_COMMANDS`
tutor picasso run-extra-commands

# Build the image
tutor images build --no-cache openedx   # or mfe
```

_Do not push an image to the GHCR registry as that can cause confusion._

## Permissions image

The permissions image sets file ownership for Redis, Meilisearch, and other data volumes. It is the stock Docker Hub image `overhangio/openedx-permissions`, not an image Picasso builds.

`DOCKER_REGISTRY` stays the GHCR hostname (`ghcr.io`) because image names and pull-secret keys use it as a host. Tutor would otherwise join that value directly to `overhangio/openedx-permissions`, producing `ghcr.iooverhangio/openedx-permissions`. `config.yml` pins the full image instead:

- **Release refs.** `DOCKER_IMAGE_PERMISSIONS` is `docker.io/overhangio/openedx-permissions:{{ TUTOR_VERSION.lstrip('v') }}`. `v21.0.9` and `21.0.9` both pull tag `21.0.9`. Regenerating the env after a Tutor bump updates the tag, even if `tutor config save` already replaced the expression with a rendered value.
- **`main`, `master`, and `nightly`.** Those git refs are not published tags. The env workflow installs that Tutor ref and sets `docker.io/overhangio/openedx-permissions:<package version>-main` (for example `23.0.0-main`). Later runs update the tag when the Tutor package version changes.
- **Manual overrides.** Version tags on the standard Docker Hub repository are treated as generated and get updated. Use another repository, a non-version tag, or a digest to keep a custom image.

Existing instances need this key added before the next env render. Keep `DOCKER_REGISTRY` as the hostname. Image names and pull-secret keys use that host, and the permissions image is published on Docker Hub.

## Image Sources

- **Open edX core** - Built from the repository and version specified in config (e.g. `EDX_PLATFORM_REPOSITORY`, `EDX_PLATFORM_VERSION`).
- **MFE** - Built according to the Picasso/MFE build steps configured for the instance.
- **Plugins** - Tutor plugins (e.g. Drydock, forum, mfe) are installed during the image build as defined in `PICASSO_EXTRA_COMMANDS` in `config.yml`.

## Modify files inside LMS or CMS pod and see changes without redeployment

Sometimes, to debug issues in live instances, we need to make changes to files inside the pod and see the changes without redeployment. This can be done in any LMS or CMS pod by following these steps:

1. Install an editor in the pod to edit files; `apt-get` does not work due to permission issues. You can use [pyvim](https://github.com/prompt-toolkit/pyvim), a pure Python Vim clone, which is available on GitHub. Run `pip install pyvim` to install it.
2. Edit any file inside the pod, for example, `/openedx/edx-platform/lms/envs/common.py`, using pyvim.
3. Restart the uwsgi process by running `kill -HUP 1`, then refresh your browser to see the changes live.

**Any changes made to files in a pod will be lost in the next deployment. This method should only be used for debugging issues.**

## Related Documentation

- [Instances Overview](index.md) - Instance lifecycle
- [Infrastructure Overview](../infrastructure/index.md) - Picasso and Drydock
- [Configuration](configuration.md) - Instance config and image names
- [Provisioning](provisioning.md) - How config is generated for a new instance

## See Also

- [Deprovisioning](deprovisioning.md) - Instance cleanup
- [Debugging](debugging.md) - Image pull and tag issues
- [User Guides: Pull Request Sandboxes](../user-guides/pull-request-sandboxes.md) - Building from PR branches
