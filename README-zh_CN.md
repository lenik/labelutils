# labelutils

协议无关的标签/票据光栅管线，供
[xprinter-tools](https://github.com/lenik/xprinter-tools)（TSPL）与
[aclas-tools](https://github.com/lenik/aclas-tools)（ESC/POS）共用。

将图片与文档（PDF、Markdown、文本、HTML、DOCX）转为 1-bit 页光栅：CSS 长度边距、
方向与 `--fit-count` 铺贴、带直方图水位线的色调预设、抖动与 PDF 预览。
打印语言通过小型后端协议接入。

## 模块

| 模块 | 内容 |
|------|------|
| `geometry` | `PageGeometry`、`RasterBackend` 协议 |
| `lengths` | CSS 长度、`MarginsMm`、最小填充/字号 |
| `tone` / `dither` | 图像类型预设、直方图水位线、抖动核 |
| `layout` / `raster` | 方向、缩放、fit-count、铺贴与渲染 |
| `docconvert` / `docfonts` / `preview` | 文档转换、字体栈、PDF 预览 |

## 后端示例

```python
class MyBackend:
    dpi = 203
    default_post = "cut"

    def mm_to_dots(self, mm, *, dpi=None): ...
    def pack_1bit_rows(self, img): ...
    def build_job(self, mono, geo, plan, *, post): ...

jobs = labelutils.render_images(paths, geo, backend=MyBackend())
```

`geo` 只需提供 `width_mm` / `height_mm`。

## 构建

```sh
meson setup build && meson test -C build
# 或
PYTHONPATH=src python3 -m unittest discover -s tests -p 'test_*.py'
```

文档可选依赖：`python3-markdown`、`python3-pymdownx`、`weasyprint`、
`python3-pymupdf`、`python3-docx`。

Debian 包名：`python3-labelutils`。

## 许可

AGPL-3.0-or-later，并含反 AI 补充限制；详见 `LICENSE`。
