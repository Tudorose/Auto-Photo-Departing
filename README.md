# Auto Photo Departing / 图片自动分割器

**Auto Photo Departing** is a lightweight Python + Tkinter desktop tool for batch splitting images. It removes the selected background color, crops the image border, splits the content into row blocks, and exports each result as a lossless PNG.

**图片自动分割器** 是一款轻量的 Python + Tkinter 桌面工具，用于批量分割图片。它按所选背景色去除背景、裁掉外围空白，并按整行背景切分内容，最后将每块结果以无损 PNG 导出。

## Features / 功能

- Batch import: select multiple images in one dialog.
- Supported input formats: PNG, JPG/JPEG, BMP, WebP, TIFF/TIF, GIF, ICO.
- Multi-frame images (GIF, animated WebP/APNG, multi-page TIFF) only process the first frame; one notice lists all such files when loading.
- Background color picking: apply the picked color to the current image or all compatible images.
- Explicit color rules: opaque colors are matched by RGB; colors with transparency are matched by RGBA and are only applied to images that have an Alpha channel.
- Live preview with zoom and pan; split results are cached so repeated preview actions do not recompute, and the scroll region follows the image while panning or zooming.
- Automatic border cropping and row-based splitting.
- Output safety: each source image writes to its own unique `<name>_output_<random>` directory.
- Reliable failure handling: partial output for one failed image is cleaned up, and successful output directories are reported when a batch is interrupted.

- 批量导入：可在文件选择框中一次选择多张图片。
- 支持输入格式：PNG、JPG/JPEG、BMP、WebP、TIFF/TIF、GIF、ICO。
- 多帧图片（GIF、动画 WebP/APNG、多页 TIFF）只处理首帧，加载时会统一列出这些文件并提示。
- 背景取色：可将所选颜色应用于当前图片，或应用于所有兼容图片。
- 取色规则明确：不透明颜色按 RGB 匹配；含透明度的颜色按 RGBA 匹配，并且只应用到带 Alpha 通道的图片。
- 实时预览，支持缩放与拖动；分割结果会缓存，重复预览不会重复计算，且滚动区域会随图像位置同步更新。
- 自动裁掉外围空白，并按整行背景切分。
- 输出安全：每张源图写入独立的 `<文件名>_output_<随机后缀>` 目录。
- 失败处理完善：单张图片输出失败会清理其临时目录；批量输出中断时会提示已成功输出的目录。

## Requirements / 环境要求

- Python 3.9 or newer / Python 3.9 及以上
- Tkinter, bundled with the official Python installer on Windows and macOS / Tkinter（Windows、macOS 官方 Python 安装包自带）
- Pillow and NumPy, listed in `requirements.txt` / Pillow、NumPy，见 `requirements.txt`

## Installation / 安装

```bash
git clone https://github.com/Tudorose/Auto-Photo-Departing.git
cd Auto-Photo-Departing
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\\Scripts\\activate

# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage / 运行

```bash
python 图片自动分割器.py
```

1. Select one or more images.
2. Click **取色** and pick the background color on the preview.
3. Optionally enable **全部应用** to apply the color to all compatible images.
4. Preview the cropped and split result, zoom/pan as needed.
5. Click **批量输出**. Each image is exported into its own output directory as `<原文件名>_partN.png`.

1. 选择一张或多张图片。
2. 点击“取色”，在预览图上点选背景颜色。
3. 可勾选“全部应用”，将颜色应用到所有兼容图片。
4. 查看裁剪与切分结果，可缩放或拖动预览。
5. 点击“批量输出”。每张图片会分别输出到独立目录，文件名为 `<原文件名>_partN.png`。

## Color and Alpha handling / 取色与 Alpha 处理

- Opaque picked colors are normalized to RGB.
- Transparent picked colors keep Alpha. When applying globally, such colors are applied only to RGBA images; RGB images are skipped and notified.
- Fully transparent pixels (`alpha == 0`) are always treated as background.
- RGB images retain matching RGB ICC profiles.
- CMYK and grayscale/`LA` images with matching ICC profiles are converted to sRGB and receive an RGB ICC profile.
- Mismatched or corrupt ICC profiles are omitted instead of being copied incorrectly.

- 不透明的取色结果统一按 RGB 处理。
- 含透明度的取色结果保留 Alpha；全局应用时只应用到 RGBA 图片，RGB 图片会被跳过并提示。
- 完全透明像素（`alpha == 0`）始终视为背景。
- RGB 图片保留匹配的 RGB ICC 配置。
- 带匹配 ICC 的 CMYK、灰度和 `LA` 图片会转换为 sRGB，并写入 RGB ICC 配置。
- 不匹配或损坏的 ICC 配置会被省略，不会错误复制。

## Output and failure handling / 输出与失败处理

- Each input image writes to a unique directory named `<原文件名>_output_<随机后缀>`.
- If saving one image fails, that image's partial output directory is removed before the error is raised.
- If a batch export is interrupted, already completed directories are kept, and the error message lists them.

- 每张输入图写入独立的 `<原文件名>_output_<随机后缀>` 目录。
- 单张图片保存失败时，会在抛出异常前删除该图片的临时输出目录。
- 批量输出中断时，已完成的目录会保留，并在错误提示中列出。

## Project structure / 项目结构

```
Auto-Photo-Departing/
├── INSTRUCTOR.md           # Development instructions
├── README.md               # This file
├── requirements.txt        # Python dependencies
├── .gitignore
└── 图片自动分割器.py        # Application entry point and implementation
```

## Release / 版本

| Version | Notes | 说明 |
| --- | --- | --- |
| 2.3 | Fixed cache handling, color/Alpha rules, ICC edge cases, GIF notice, and file format support. | 修复缓存处理、取色/Alpha 规则、ICC 边缘情况、GIF 提示，并扩展文件格式支持。 |

## License / 许可证

This project does not specify an open-source license yet. Contact the author before redistributing it.
本项目暂未指定开源许可证，转载或再分发前请联系作者。
