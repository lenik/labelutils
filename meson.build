project(
    'labelutils',
    version: run_command(
        'sh',
        '-c', '''
        # Prefer VERSION (synced from debian/changelog) so open stanzas
        # feed configure_file @VERSION@ before the matching tag exists.
        v=
        if [ -f VERSION ]; then
            v=$(head -n1 VERSION | tr -d '\r')
            v=${v#v}
        fi
        if [ -z "$v" ]; then
            v=$(command -v zfr >/dev/null 2>&1 && zfr version -c 2>/dev/null || true)
        fi
        if [ -z "$v" ]; then
            v="0.0.0" # FIXED TO 0.0.0, DO NOT MODIFY
        fi
        printf '%s' "$v"
        ''',
        check: false,
    ).stdout().strip(),
    license: 'AGPL-3.0-or-later',
)

project_author = 'Lenik'
project_email = 'labelutils@bodz.net'
project_year = 2026

py = import('python').find_installation('python3')
asciidoctor = find_program('asciidoctor', required: true)

prefix = get_option('prefix')
datadir = prefix / get_option('datadir')
mandir = prefix / get_option('mandir')
pkgdocdir = datadir / 'doc' / meson.project_name()

version_cfg = configuration_data()
version_cfg.set('VERSION', meson.project_version())

labelutils_version_py = configure_file(
    input: 'src/labelutils/_version.py.in',
    output: 'labelutils_version.py',
    configuration: version_cfg,
)

install_subdir(
    'src/labelutils',
    install_dir: py.get_install_dir(),
    exclude_directories: ['__pycache__'],
    exclude_files: ['*.pyc', '_version.py', '_version.py.in'],
)

# Meson-substituted version module.
install_data(
    labelutils_version_py,
    install_dir: py.get_install_dir() / 'labelutils',
    rename: '_version.py',
)

# .dist-info from a real wheel (pyproject.toml → python -m build).
meson.add_install_script(
    py.full_path(),
    meson.project_source_root() / 'packaging' / 'pypi' / 'install_dist_info.py',
    meson.project_source_root(),
    py.get_install_dir(),
    meson.project_name(),
    meson.project_version(),
)

# Overlay configured _version.py into build/labelutils for unit tests.
labelutils_build = custom_target(
    'labelutils-builddir',
    input: [labelutils_version_py],
    output: 'labelutils.stamp',
    command: [
        'sh',
        '-c',
        'rm -rf "$2/labelutils" && cp -a "$1" "$2/labelutils" && cp -f "$3" "$2/labelutils/_version.py" && touch "$4"',
        'sh',
        meson.project_source_root() / 'src' / 'labelutils',
        meson.project_build_root(),
        labelutils_version_py,
        '@OUTPUT@',
    ],
    build_by_default: true,
)

install_data(
    'completions/labelutils.bash',
    install_dir: datadir / 'bash-completion' / 'completions',
    rename: 'labelutils',
)

install_data(
    [
        'LICENSE',
        'README.md',
        'README-zh_CN.md',
    ],
    install_dir: pkgdocdir,
)

# Bundled preview fonts (霞鹜文楷 / LXGW WenKai) — also under share for non-Python tools.
install_data(
    [
        'assets/LXGWWenKai-Regular.ttf',
        'assets/OFL-LXGWWenKai.txt',
    ],
    install_dir: py.get_install_dir() / 'labelutils' / 'assets',
)
install_data(
    [
        'assets/LXGWWenKai-Regular.ttf',
        'assets/OFL-LXGWWenKai.txt',
    ],
    install_dir: datadir / 'labelutils' / 'fonts',
)

custom_target(
    'labelutils-man',
    input: 'man/labelutils.adoc',
    output: 'labelutils.1',
    command: [
        asciidoctor,
        '-b', 'manpage',
        '-a', 'project-version=' + meson.project_version(),
        '-a', 'project-year=@0@'.format(project_year),
        '-a', 'project-author=' + project_author,
        '-a', 'project-email=' + project_email,
        '-o', '@OUTPUT@',
        '@INPUT@',
    ],
    build_by_default: true,
    install: true,
    install_dir: mandir / 'man1',
)

test(
    'python-unit',
    py,
    args: ['-m', 'unittest', 'discover', '-s', (meson.project_source_root() / 'tests'), '-p', 'test_*.py'],
    env: [
        'PYTHONPATH='
        + meson.project_build_root()
        + ':'
        + (meson.project_source_root() / 'src'),
    ],
    depends: [labelutils_build],
    timeout: 120,
)

run_target(
    'look',
    command: [
        find_program('zfr'),
        'build',
        '--look',
        '-C', meson.project_source_root(),
        '-b', meson.project_build_root(),
    ],
)
