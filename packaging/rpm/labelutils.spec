# Version is injected by packaging/rpm/Makefile via `zfr version`.
# RPM Version cannot contain '-'; use `zfr version -r` (hyphens → '_').
# srcversion is the unsanitized Meson/git version and names the tarball.
%{!?version:%global version 0.0.0}
%{!?srcversion:%global srcversion %{version}}
# Python / script package — no ELF debuginfo payloads.
%global debug_package %{nil}

Name:           labelutils
Version:        %{version}
Release:        1%{?dist}
Summary:        Protocol-agnostic raster pipeline for label printers
BuildArch:      noarch

License:        AGPL-3.0-or-later
URL:            https://github.com/lenik/labelutils
Packager:       Lenik (谢继雷) <labelutils@bodz.net>
Source0:        %{name}-%{srcversion}.tar.xz

BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  python3
BuildRequires:  python3-pillow
BuildRequires:  asciidoctor

Requires:       python3
Requires:       python3-pillow
Requires:       fonts-lxgw-wenkai
Recommends:     python3-markdown
Recommends:     python3-pymdownx
Recommends:     weasyprint
Recommends:     python3-pymupdf
Recommends:     python3-docx

%description
labelutils is a Python library shared by printer tools (xprinter-tools,
aclas-tools, ...). It turns images and documents (PDF, Markdown, text,
HTML, DOCX) into 1-bit page rasters: CSS-length margins and font floors,
orientation and fit-count tiling, tone presets with histogram waterlines,
modern dithering kernels and PDF previews.

Printer languages (TSPL, ESC/POS, ...) plug in through a small
RasterBackend protocol that packs bits and frames jobs.

%prep
%setup -q -n %{name}-%{srcversion}

%build
meson setup build \
    --prefix=%{_prefix} \
    --bindir=%{_bindir} \
    --datadir=%{_datadir} \
    --mandir=%{_mandir} \
    --sysconfdir=%{_sysconfdir} \
    --localstatedir=%{_localstatedir} \
    --buildtype=plain
meson compile -C build

%install
meson install -C build --destdir=%{buildroot}

%files
%{_datadir}/bash-completion/completions/labelutils
%{_mandir}/man1/labelutils.1*
%{_datadir}/doc/%{name}/
/usr/lib/python3*/site-packages/labelutils/
/usr/lib/python3*/site-packages/labelutils-*.dist-info/

%changelog
* Mon Dec 14 2026 Lenik (谢继雷) <labelutils@bodz.net>
- Initial RPM packaging for the shared labelutils library.
