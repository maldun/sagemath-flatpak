# SageMath Flatpak

**Unofficial** flatpak packaging of [SageMath](https://www.sagemath.org/); not
affiliated with or endorsed by the Sage project. SageMath itself is GPL-3.0-or-later.

Builds SageMath 10.9 from its git release tag. Every third-party source file
Sage builds (~265 packages: PARI, FLINT, GAP, Maxima, ...) is listed with its
sha256 in `sage-upstream-sources.json`, so flatpak-builder downloads and verifies
everything up front and the build itself runs without network access.

## Build & install

Requirements: Linux x86-64 with `flatpak`, ~25 GB free disk space, 8+ GB RAM.

    git clone <this repo> && cd <repo>
    ./build.sh                 # build + install for the current user
    ./build.sh --bundle        # also write sagemath-10.9.flatpak
    ./build.sh --jobs 8        # limit parallel compile jobs

The script adds the Flathub remote (user), installs `org.flatpak.Builder` and the
Freedesktop SDK 25.08 if needed, and writes a log to `build.log`. Without the
script:

    flatpak install --user flathub org.flatpak.Builder
    flatpak run --filesystem=host org.flatpak.Builder --user --install --force-clean \
        --install-deps-from=flathub --ccache --repo=repo build-dir org.sagemath.SageMath.yml

Takes about 40 min on 24 cores (incl. export), several hours on 4 cores;
installed size ~4 GB. Re-running is fast: finished modules are cached in
`.flatpak-builder/` (delete it to reclaim ~17 GB).
The first launch takes ~1–2 min (one-time cache setup), later starts take ~1 s.

## Use

    flatpak run org.sagemath.SageMath                                  # console
    flatpak run org.sagemath.SageMath script.sage                      # run a script
    flatpak run --command=sagemath-notebook org.sagemath.SageMath      # JupyterLab

Both commands also show up in the application menu ("SageMath", "SageMath Notebook").
Optional shell alias: `alias sage='flatpak run org.sagemath.SageMath'`.

## Bundle for another machine

    ./build.sh --bundle        # writes sagemath-10.9.flatpak (~1.5 GB)
    # on the target (needs the Flathub remote for the SDK runtime):
    flatpak install --user sagemath-10.9.flatpak

## Design notes

- Runtime is `org.freedesktop.Sdk//25.08` (not the Platform): Sage needs
  gcc/gfortran at run time for Cython. GCC 15 / Python 3.13.
- Sage lives in place at `/app/sage` (SAGE_ROOT), like a normal source install,
  but with `--disable-editable`: OSTree zeroes file mtimes, which makes the
  editable meson-python loader try to recompile Sage on every import;
  `--enable-fat-binary` so it runs on any x86-64 CPU. Docs are disabled.
- `DOT_SAGE` and Jupyter config live under `~/.var/app/org.sagemath.SageMath/`,
  so they do not clash with a natively installed Sage.
- Extra modules: Boost headers and GNU bc (Sage prerequisites missing from the
  SDK).
- The sandbox has a private `/tmp`; keep files you pass to Sage under `$HOME`.
- Permissions: home directory, network (Jupyter on localhost), display.

## Updating to a new Sage release

    git clone --depth 1 --branch 10.10 https://github.com/sagemath/sage.git /tmp/sage-src
    tools/generate-sources.py /tmp/sage-src -o sage-upstream-sources.json
    git -C /tmp/sage-src rev-parse HEAD     # -> commit: in the manifest

Then set `tag:` and `commit:` of the git source in the manifest, add a
`<release>` entry to `data/org.sagemath.SageMath.metainfo.xml`, and rebuild.
If the new release needs a different Python, adjust `--python` (the SDK 25.08
has 3.13). The generator picks, per package, the plain source tarball or the
wheel matching the runtime's Python/arch, and includes optional packages that
standard ones depend on; it warns if a package has no usable file.

## Files

- `org.sagemath.SageMath.yml`: flatpak-builder manifest
- `sage-upstream-sources.json`: pinned third-party sources (generated)
- `tools/generate-sources.py`: generator for that file
- `build.sh`: build/install/bundle helper
- `data/`: launcher scripts, desktop entries, AppStream metainfo
