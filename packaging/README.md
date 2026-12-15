# Optional packaging

Platform recipes aligned with `debian/`. Version: `zfr version`.

Local builds: `make -C packaging/<platform>` (or `… local`). `lib/host.sh`
checks whether this host can build a target (`can-local`).

Remote builds (`.config/zephyr/<packaging>.build-host`) are orchestrated by
**gh-makerelease**, not by these Makefiles.

| Platform | Directory | Build |
|----------|-----------|-------|
| PyPI     | pypi/     | `make -C packaging/pypi` → `out/*.whl` + `*.tar.gz` |
| RPM      | rpm/      | `make -C packaging/rpm srpm` |
| Win32    | win32/    | `make -C packaging/win32` (innosetup/wix: `build.cmd` / `build.ps1`) |
| macOS    | macos/    | `make -C packaging/macos` |
| Arch     | arch/     | `make -C packaging/arch` |
| FreeBSD  | freebsd/  | `make -C packaging/freebsd` |

`.dist-info` for Debian/Meson installs comes from a wheel built at
`meson install` time (`packaging/pypi/install_dist_info.py`).
`zfr publish` uploads wheels/sdists to PyPI when configured.

Win32 artifacts:

- `win32/mingw/` → `<pkg>_mingw-<ver>.exe`
- `win32/innosetup/` → `<pkg>-<ver>.exe`
- `win32/wix/` → `<pkg>-<ver>.msi`
