project(
    'labelutils',
    version: run_command(
        'sh',
        '-c', '''
        v=$(
            command -v zfr >/dev/null 2>&1 && zfr version 2>/dev/null || true
        )
        if [ -z "$v" ] && [ -f VERSION ]; then
            v=$(head -n1 VERSION | tr -d '\r')
            v=${v#v}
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

prefix = get_option('prefix')
datadir = prefix / get_option('datadir')
pkgdocdir = datadir / 'doc' / 'python3-labelutils'

install_subdir(
    'src/labelutils',
    install_dir: py.get_install_dir(),
    exclude_directories: ['__pycache__'],
    exclude_files: ['*.pyc'],
)

install_data(
    [
        'LICENSE',
        'README.md',
    ],
    install_dir: pkgdocdir,
)

test(
    'python-unit',
    py,
    args: ['-m', 'unittest', 'discover', '-s', (meson.project_source_root() / 'tests'), '-p', 'test_*.py'],
    env: [
        'PYTHONPATH=' + (meson.project_source_root() / 'src'),
    ],
)
