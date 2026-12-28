# Run PawTwin offline in one terminal

Use a regular account in WSL2 Ubuntu or Linux x86-64. Open the directory containing `VERSION`. With a trusted RC8 checkout and the local inputs described below, run one command. Replace both example directories with your own Linux paths.

```bash
python3.14 -IB scripts/local_demo.py --wheels "/path/to/wheels" --packs "/path/to/packs"
```

Wait for **Ready at http://127.0.0.1:8739/** before opening [the local demo](http://127.0.0.1:8739/). Keep the terminal open. In WSL2, use your Windows browser if localhost forwarding is enabled. Follow the [three-role walkthrough](../JUDGE.md). Only use photos you are allowed to process. Every gift is simulated.

Press **Ctrl+C** in that terminal to stop the app and remove its temporary environment, simulated ledgers, input copies and caches. Your original files and any artwork already downloaded to your browser remain. Every launch starts fresh.

## What to have locally

| Requirement | Check |
|---|---|
| Host | CPython 3.14 with venv and bundled pip, glibc 2.34 or newer, a PyTorch-compatible CPU and free space in `/var/tmp`. Linux filesystems must allow execution there. |
| Fonts | DejaVu core and extra plus Noto Sans CJK, or the compatible Windows fonts visible to WSL. The launcher checks both Latin and Chinese rendering. |
| Wheels | The 18 approved Linux CPU and ASGI archives in [packages.json](packages.json). See [dependency preparation](dependencies.md). |
| Packs | `app-photos.zip` and `pawtwin-dinov2-small.zip` from the [input guide](../origins/README.md). Keep their names, contents and original archive bytes. Keep the [credits and notices](../THIRD_PARTY.md) with your authorized copies. |

Keep the two input directories outside the checkout. The launcher verifies the wheel and pack hashes before installation, uses a fresh virtual environment and checks 68 extracted inputs. It reuses a Python file inventory from the container recipe. Docker, administrator access, accounts and an internet connection are unnecessary. It never downloads missing resources. The source package contains no weights, photos, installed packages or fonts.

## Check the release without leaving a server running

```bash
python3.14 -IB scripts/local_demo.py --wheels "/path/to/wheels" --packs "/path/to/packs" --check
```

This runs the application unit tests, compares DINOv2 and HSV on four example photos and checks 24 ordered result positions. It also exercises postcard creation, simulated support and separate review. Finally it starts the real app, asks for strict readiness of both models and storage, then shuts down. Look for **Checks passed** and **Temporary workspace removed**. The test does not require the separate notebook dataset.

## If startup stops

- **Port unavailable** — append `--port 8741` to either command and use the address printed by the launcher.
- **Missing or redirected file** — supply real directories containing the named files. In WSL use paths such as `/mnt/d/pawtwin-inputs/wheels`.
- **Digest mismatch** — return to the reviewed source and input copies. Repacking an archive may change its bytes. Keep the checks enabled.
- **Environment or warm-up error** — check the CPython version, local venv support, fonts, CPU compatibility, available RAM and disk space. Use `--check` for details. The launcher waits up to three minutes for the final server warm-up.
- **Forced termination** — a power loss or forced kill may prevent cleanup. The terminal displays the exact private workspace path at startup. After confirming that the corresponding process has stopped, inspect only that directory for leftover files. Local deletion cannot erase backups or guarantee secure media disposal.

The launcher sets `MALLOC_ARENA_MAX=2` and `MALLOC_MMAP_THRESHOLD_=4194304` for the server only, matching the private Linux service. Shell variables are not inherited. Keep the same CPU thread limits for performance comparisons.
