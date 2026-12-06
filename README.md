# Auto Photo Departing

**Auto Photo Departing** is a lightweight desktop application for splitting images in batches.
It is built with Python and Tkinter, so it runs on Windows, macOS, and Linux without a compiled runtime.

**图片自动分割器** 是一款轻量的桌面图片批量分割工具，使用 Python + Tkinter 构建，无需编译，安装依赖后即可运行。

## Features

- Batch import: pick individual images or an entire folder
- Flexible splitting: by rows and columns or by custom tile size
- Live preview before exporting
- One-click export with configurable output directory and file naming
- Pure Python + Tkinter, no proprietary runtime required

## Screenshots

> Add screenshots here, for example `docs/screenshot-main.png`.

## Requirements

- Python 3.9 or newer
- Tkinter (bundled with the official Python installer on Windows and macOS)
- Third-party dependencies listed in `requirements.txt` (if any)

## Installation

```bash
git clone https://github.com/Tudorose/Auto-Photo-Departing.git
cd Auto-Photo-Departing
python -m venv .venv
```

Activate the virtual environment:

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

Select images or a folder, choose the splitting parameters, preview the result, and export.

## Build a Windows executable (optional)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name Auto-Photo-Departing main.py
```

The executable is written to `dist/Auto-Photo-Departing.exe`.

## Project structure

```
Auto-Photo-Departing/
├── main.py              # Application entry point
├── requirements.txt     # Dependencies (if any)
├── README.md
└── .gitignore
```

## Release

| Version | Notes |
| --- | --- |
| 1.0 | First public release |

## Contributing

Issues and pull requests are welcome. Please keep the interface text bilingual (Chinese and English) where practical.

## License

This project does not specify an open-source license yet. Contact the author before redistributing it.

---

# 中文说明

**图片自动分割器** 是一款基于 Python + Tkinter 的桌面应用，用于批量分割图片。

## 功能

- 批量导入：支持单张图片或整个文件夹
- 灵活分割：按行列或自定义尺寸切分
- 导出前实时预览
- 一键导出，可配置输出目录与文件命名
- 纯 Python + Tkinter，无需额外运行时

## 界面截图

> 可在此处添加截图，例如 `docs/screenshot-main.png`。

## 环境要求

- Python 3.9 及以上
- Tkinter（Windows / macOS 官方安装包自带）
- `requirements.txt` 中列出的第三方依赖（如有）

## 安装

```bash
git clone https://github.com/Tudorose/Auto-Photo-Departing.git
cd Auto-Photo-Departing
python -m venv .venv
```

激活虚拟环境：

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

安装依赖：

```bash
pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

选择图片或文件夹，设置分割参数，预览效果后导出即可。

## 打包为可执行文件（可选）

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name Auto-Photo-Departing main.py
```

生成的可执行文件位于 `dist/Auto-Photo-Departing.exe`。

## 版本

| 版本 | 说明 |
| --- | --- |
| 1.0 | 首个公开版本 |

## 许可证

本项目暂未指定开源许可证，转载或再分发前请联系作者。
