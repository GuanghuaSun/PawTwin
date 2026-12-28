# CPU dependencies for the three-role demo

The [application lock](requirements-linux-amd64.lock) covers `python -m src.serve55` and the tests in this checkout. It pins 18 wheels for this target, including the Uvicorn HTTP server. No external model API is used. The [analysis notebook](../notebooks/README.md) needs only a CPU kernel with NumPy, Pillow and IPython. The image-level replay uses the separate Jupyter lock and two input folders. For an offline app test see [Local setup](LOCAL.md).

## Supported environment

- Linux x86-64 with glibc 2.34 or later, ordinary CPython 3.14 with `venv` and pip, and a CPU supported by the [PyTorch Linux wheel](https://pytorch.org/get-started/locally/). A different Python ABI, processor architecture, or OS needs its own tested lock. In WSL use a private Linux directory for the virtual environment and session state.
- This rehearsal used WSL2 Ubuntu 26.04.1, glibc 2.43, CPython 3.14.4 and pip 25.1.1. The 18 wheel archives include cryptography, cffi and pycparser. Allow additional space for extraction, the installed environment, photos, model, temporary files and caches. The lock does not install or pin the OS, interpreter or pip bootstrap.
- Use system DejaVu fonts for Latin captions and Noto CJK for East Asian names on Linux. When WSL can access Windows fonts, the card renderer may prefer those fonts. Fonts affect postcard layout and JPEG bytes. They do not participate in the retrieval comparison. No fonts ship here.
- The production path in this local rehearsal uses PyTorch CPU, NumPy and Pillow. The server selects `PAWTWIN_DINO_BACKEND=torch`. Set that variable explicitly when calling the retrieval library directly. Historical Streamlit, MobileNet, CLIP and Transformers paths are outside this lock. Uvicorn handles HTTP/1.1 with h11. SQLite uses the Python standard library. It needs no CUDA install.

## Install from a local wheel directory

Run these Bash commands from the repository root. Use a fresh working copy for the tests. Set `PACKS` to the absolute directory of the [two approved input archives](../origins/README.md). Set `WHEELHOUSE` to the absolute path of a trusted wheel directory containing the exact filenames in [packages.json](packages.json). Keep it outside the checkout. If the files are missing, the optional preparation step below can populate an empty directory before going offline.

```bash
set -euo pipefail
: "${WHEELHOUSE:?Set WHEELHOUSE to an absolute local directory}"
: "${PACKS:?Set PACKS to an absolute local directory with both approved input archives}"
work="$(mktemp -d /var/tmp/pawtwin-env.XXXXXXXX)"
python3.14 -m venv "$work/venv"
PY="$work/venv/bin/python"
"$PY" -I -B -m pip --isolated install --no-cache-dir --no-index \
  --find-links "$WHEELHOUSE" --only-binary=:all: --require-hashes \
  --report "$work/install.json" -r deploy/requirements-linux-amd64.lock
"$PY" -I -B -m pip --isolated check
"$PY" -I -B -c 'import numpy, PIL, torch; print(numpy.__version__, PIL.__version__, torch.__version__, torch.version.cuda)'
"$PY" -IB scripts/inputs41.py app --packs "$PACKS"
PAWTWIN_DINO_BACKEND=torch "$PY" -B -m unittest discover -s tests -v
```

Expect NumPy 2.5.5, Pillow 13.0.0, torch 2.14.1+cpu and `None` for CUDA. The isolated application tests use loopback HTTP, so keep the local interface enabled even with internet disabled. The checkout does not include photos or a checkpoint. This step installs the inputs before running tests that read the catalog. For repeat checks, omit `--packs "$PACKS"` on the `inputs41.py` line. Keep installed assets and the working tree private. To prepare tests without writing inputs here, use [the temporary launcher](LOCAL.md) instead. Keep the installation report local because pip records filesystem paths.

[pip's hash checking](https://pip.pypa.io/en/stable/topics/secure-installs/) compares every distribution with its pinned archive digest. [Offline installation](https://pip.pypa.io/en/stable/cli/pip_install/) restricts package discovery to the wheel directory. [pip check](https://pip.pypa.io/en/stable/cli/pip_check/) verifies installed dependency constraints. These checks serve different purposes. None measures retrieval quality or replaces an upstream vulnerability review.

## Optional wheel preparation on a connected matching host

Skip this step for an existing approved wheel directory. These commands download dependencies only. They do not fetch model weights, photo inputs, or submit any project files. Use an empty wheel directory and an isolated Python 3.14 environment on the same architecture. Fetch CPU torch separately from the other seventeen pinned wheels. Dependency traversal is disabled only during prefetch. Run the full offline install above after transfer.

```bash
set -euo pipefail
: "${WHEELHOUSE:?Set WHEELHOUSE to a new empty local directory}"
mkdir -p "$WHEELHOUSE"
prep="$(mktemp -d /var/tmp/pawtwin-fetch.XXXXXXXX)"
python3.14 -m venv "$prep/venv"
grep '^torch==' deploy/requirements-linux-amd64.lock > "$prep/torch.txt"
grep -v '^torch==' deploy/requirements-linux-amd64.lock > "$prep/other.txt"
for part in torch other; do
  index=https://pypi.org/simple
  if [ "$part" = torch ]; then index=https://download.pytorch.org/whl/cpu; fi
  "$prep/venv/bin/python" -I -B -m pip --isolated download --no-cache-dir \
    --index-url "$index" --no-deps --require-hashes --only-binary=:all: \
    --dest "$WHEELHOUSE" -r "$prep/$part.txt"
done
```

## What the inventory records

[packages.json](packages.json) links to each upstream project and package index. It records the version, exact wheel, archive and metadata SHA-256 values, direct or transitive status, active dependency edges, license evidence and hashes for notices found inside the distributions. The five direct inputs are `cryptography`, `numpy`, `pillow`, `torch` and `uvicorn`. The Linux cryptography wheel depends on cffi, which uses pycparser. Uvicorn requires Click and h11 on this target. PyTorch pulls in filelock, fsspec, Jinja2, NetworkX, setuptools, SymPy and typing-extensions. Jinja2 needs MarkupSafe and SymPy needs mpmath.

The license field uses [the wheel's declared expression](https://packaging.python.org/en/latest/specifications/core-metadata/#license-expression) where present. The h11 wheel declares MIT in its License field. For Jinja2, mpmath, setuptools and SymPy the inventory uses the reviewed top-level license file. A label for a distribution may omit separate conditions for bundled binaries or vendored packages. Preserve the actual license and notice files, including those of bundled components, and review their conditions before redistributing wheels, virtual environments or images. This source package contains none of those binaries. A dependency's terms remain independent of the application's original code license.

When changing a version, recheck the wheel provenance and notices, regenerate the full target lock and inventory, install into a fresh environment, and rerun both the application and ranking tests. Treat any unexpected hash as a stop condition for that file.
