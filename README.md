# labelutils

Protocol-agnostic raster pipeline shared by
[xprinter-tools](https://github.com/lenik/xprinter-tools) (TSPL) and
[aclas-tools](https://github.com/lenik/aclas-tools) (ESC/POS).

It turns images and documents (PDF, Markdown, text, HTML, DOCX) into 1-bit
page rasters: CSS-length margins, orientation, `--fit-count` tiling, tone
presets with a histogram waterline, dithering, and PDF previews. Printer
languages plug in through a small backend protocol.

## Modules

| Module       | Contents                                                     |
|--------------|--------------------------------------------------------------|
| `geometry`   | `PageGeometry`, `RasterBackend` protocols, `page_box_dots`   |
| `lengths`    | CSS lengths, `MarginsMm`, min-fill / min-font defaults       |
| `tone`       | image-type presets, `ImageAdjust`, histogram waterline       |
| `dither`     | Floyd/Atkinson/…, blue-noise, Ostromoukhov, Zhou-Fang, …     |
| `layout`     | orientation, scale/fit, fit-count tiling, `ImageRenderPlan`  |
| `raster`     | `place_raster`, `prepare_image`, `render_images`             |
| `docconvert` | txt/md/html/docx/pdf → page jobs (`render_document_pages`)   |
| `docfonts`   | `DocFonts` sans/serif/mono stacks + body role (sans/serif/mono) |
| `preview`    | full-page PDF previews                                       |

## Backends

A backend supplies the printer language. Bit polarity differs between
languages, so `pack_1bit_rows` always lives in the backend:

```python
class MyBackend:
    dpi = 203
    default_post = "cut"

    def mm_to_dots(self, mm, *, dpi=None): ...
    def pack_1bit_rows(self, img): ...          # -> (bytes, width_bytes, h)
    def build_job(self, mono, geo, plan, *, post): ...   # -> bytes

jobs = labelutils.render_images(paths, geo, backend=MyBackend())
```

`geo` is any object with `width_mm` / `height_mm`.

## Build

```sh
meson setup build && meson test -C build
# or
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
```

Optional runtime helpers for documents: `python3-markdown`,
`python3-pymdownx`, `weasyprint`, `python3-pymupdf`, `python3-docx`.

## License

AGPL-3.0-or-later with an anti-AI supplemental restriction; see `LICENSE`.
