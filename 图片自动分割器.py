import math
import os
import shutil
import tkinter as tk
from io import BytesIO
from pathlib import Path
from tempfile import mkdtemp
from tkinter import filedialog, messagebox

import numpy as np
from PIL import Image, ImageCms, ImageTk, UnidentifiedImageError


PROFILE_MODE_COLORSPACE = {
    "RGB": "RGB",
    "RGBA": "RGB",
    "L": "GRAY",
    "LA": "GRAY",
    "CMYK": "CMYK",
}
RGB_PROFILE_SOURCE_MODES = {"RGB", "RGBA", "P", "YCbCr"}


def _profile_data(profile):
    try:
        return bytes(ImageCms.ImageCmsProfile(profile).tobytes())
    except Exception:
        return None


def _profile_colorspace(profile):
    core = getattr(profile, "profile", profile)
    colorspace = str(getattr(core, "xcolor_space", "")).strip().upper()
    return "GRAY" if colorspace == "L" else colorspace


def normalize_picked_color(color):
    """统一拾取颜色：不透明颜色去掉 Alpha，透明颜色保留 Alpha。"""
    color = tuple(int(value) for value in color)
    if len(color) == 4 and color[3] == 255:
        return color[:3]
    return color


def color_applies_to_image(color, img):
    """含 Alpha 的取色只用于带 Alpha 的图片，避免跨格式误删内容。"""
    return len(color) < 4 or (img.ndim == 3 and img.shape[-1] == 4)


def load_image(path):
    """读取 RGB/RGBA 像素，只保留与像素色彩空间匹配的 ICC 信息。"""
    with Image.open(path) as source:
        info = source.info.copy()
        has_alpha = bool(source.has_transparency_data or info.get("transparency") is not None)
        target_mode = "RGBA" if has_alpha else "RGB"
        try:
            n_frames = int(getattr(source, "n_frames", 1))
        except Exception:
            n_frames = 1
        metadata = {"dpi": info.get("dpi"), "n_frames": n_frames}
        profile_bytes = info.get("icc_profile")
        if profile_bytes is None:
            return np.array(source.convert(target_mode)), metadata

        profile_bytes = bytes(profile_bytes)
        try:
            source_profile = ImageCms.getOpenProfile(BytesIO(profile_bytes))
            profile_cs = _profile_colorspace(source_profile)
        except Exception:
            source_profile = None
            profile_cs = ""

        # 像素已经是 RGB/RGBA 时，只有 RGB ICC 才能随像素一起保存。
        if profile_cs == "RGB" and source.mode in RGB_PROFILE_SOURCE_MODES:
            converted = source.convert(target_mode)
            metadata["icc_profile"] = profile_bytes
            return np.array(converted), metadata

        # CMYK/灰度有可用 ICC 时，先转成 sRGB，再嵌入 sRGB 配置。
        expected_cs = PROFILE_MODE_COLORSPACE.get(source.mode)
        if source_profile is not None and expected_cs and profile_cs == expected_cs:
            try:
                srgb_profile = ImageCms.createProfile("sRGB")
                srgb_icc = _profile_data(srgb_profile)
                if source.mode == "LA":
                    # ImageCms 不直接接受 LA：灰度通道单独转换，Alpha 原样保留。
                    gray = source.getchannel("L")
                    transform = ImageCms.buildTransform(
                        source_profile,
                        srgb_profile,
                        "L",
                        "RGB",
                        renderingIntent=ImageCms.Intent.PERCEPTUAL,
                    )
                    rgb = ImageCms.applyTransform(gray, transform)
                    converted = Image.merge("RGBA", (*rgb.split(), source.getchannel("A")))
                elif target_mode == "RGB":
                    transform = ImageCms.buildTransform(
                        source_profile,
                        srgb_profile,
                        source.mode,
                        "RGB",
                        renderingIntent=ImageCms.Intent.PERCEPTUAL,
                    )
                    converted = ImageCms.applyTransform(source, transform)
                else:
                    converted = None

                if converted is not None:
                    if srgb_icc:
                        metadata["icc_profile"] = srgb_icc
                    return np.array(converted), metadata
            except Exception:
                pass

        # ICC 损坏、不匹配或无法可靠转换时，宁可省略配置，不伪造不匹配的文件。
        return np.array(source.convert(target_mode)), metadata


def find_background(img, remove_color, tolerance=50):
    """返回背景掩码；RGBA 的完全透明像素始终视为背景。"""
    color = np.asarray(remove_color, dtype=np.int32)
    lower = np.clip(color[:3] - tolerance, 0, 255)
    upper = np.clip(color[:3] + tolerance, 0, 255)
    background = np.all((img[..., :3].astype(np.int32) >= lower) & (img[..., :3].astype(np.int32) <= upper), axis=-1)

    if img.shape[-1] == 4:
        alpha = img[..., 3].astype(np.int32)
        if color.size >= 4:
            lower_alpha = max(0, int(color[3]) - tolerance)
            upper_alpha = min(255, int(color[3]) + tolerance)
            background &= (alpha >= lower_alpha) & (alpha <= upper_alpha)
        background |= alpha == 0

    return background


def crop_border(img, background):
    rows, cols = np.where(~background)
    if rows.size == 0:
        return img, background
    return img[rows.min():rows.max() + 1, cols.min():cols.max() + 1], background[rows.min():rows.max() + 1, cols.min():cols.max() + 1]


def split_rows(img, background):
    """仅按整行背景切分；所有块保留裁剪后的共同宽度。"""
    content_rows = (~background).any(axis=1)
    edges = np.diff(np.r_[False, content_rows, False].astype(np.int8))
    starts = np.where(edges == 1)[0]
    ends = np.where(edges == -1)[0]
    return [img[start:end, :] for start, end in zip(starts, ends)]


def crop_split_internal(img, remove_color, tolerance=50):
    if remove_color is None:
        return [img]
    background = find_background(img, remove_color, tolerance)
    cropped, cropped_background = crop_border(img, background)
    if cropped_background.all():
        return [img]
    return split_rows(cropped, cropped_background)


def save_blocks(source_path, blocks, metadata=None):
    """无损保存 PNG；单个来源失败时清理该来源的部分结果。"""
    source = Path(source_path).resolve()
    out_dir = Path(mkdtemp(prefix=f"{source.stem}_output_", dir=source.parent))
    metadata = metadata or {}
    options = {key: metadata[key] for key in ("icc_profile", "dpi") if metadata.get(key)}

    try:
        for idx, block in enumerate(blocks, start=1):
            Image.fromarray(block).save(out_dir / f"{source.stem}_part{idx}.png", format="PNG", compress_level=6, **options)
    except Exception:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise

    return out_dir


class ImageSplitterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("图片自动分割器")
        self.images = []
        self.current_index = None

        self.left_frame = tk.Frame(root, width=250)
        self.left_frame.pack(side=tk.LEFT, fill=tk.Y)
        self.right_frame = tk.Frame(root)
        self.right_frame.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        self.canvas_thumb = tk.Canvas(self.left_frame)
        self.scrollbar_thumb = tk.Scrollbar(self.left_frame, orient="vertical", command=self.canvas_thumb.yview)
        self.scroll_frame = tk.Frame(self.canvas_thumb)
        self.scroll_frame.bind("<Configure>", lambda e: self.canvas_thumb.configure(scrollregion=self.canvas_thumb.bbox("all")))
        self.canvas_thumb.create_window((0,0), window=self.scroll_frame, anchor="nw")
        self.canvas_thumb.configure(yscrollcommand=self.scrollbar_thumb.set)
        self.canvas_thumb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar_thumb.pack(side=tk.RIGHT, fill=tk.Y)

        self.right_canvas_frame = tk.Frame(self.right_frame)
        self.right_canvas_frame.pack(fill=tk.BOTH, expand=True)
        self.preview_canvas = tk.Canvas(self.right_canvas_frame, bg="grey")
        self.v_scroll = tk.Scrollbar(self.right_canvas_frame, orient="vertical", command=self.preview_canvas.yview)
        self.h_scroll = tk.Scrollbar(self.right_canvas_frame, orient="horizontal", command=self.preview_canvas.xview)
        self.preview_canvas.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.h_scroll.grid(row=1, column=0, sticky="ew")
        self.right_canvas_frame.grid_rowconfigure(0, weight=1)
        self.right_canvas_frame.grid_columnconfigure(0, weight=1)

        self.controls_frame = tk.Frame(self.right_frame)
        self.controls_frame.pack(fill=tk.X)
        self.color_preview = tk.Label(self.controls_frame, text="未选色", bg="white", width=20)
        self.color_preview.pack(side=tk.LEFT, padx=5)
        self.btn_pick_color = tk.Button(self.controls_frame, text="取色", command=self.activate_pick_color)
        self.apply_all_var = tk.BooleanVar(value=False)
        self.chk_apply_all = tk.Checkbutton(
            self.controls_frame,
            text="全部应用（含透明度时仅限 RGBA）",
            variable=self.apply_all_var,
        )
        self.chk_apply_all.pack(side=tk.LEFT, padx=5)
        self.btn_pick_color.pack(side=tk.LEFT, padx=5)
        self.btn_output_all = tk.Button(self.controls_frame, text="批量输出", command=self.save_all, state=tk.DISABLED)
        self.btn_output_all.pack(side=tk.RIGHT, padx=5)

        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.preview_size = (0, 0)
        self.last_x = None
        self.last_y = None
        self.pick_color_mode = False

        self.preview_canvas.bind("<MouseWheel>", self.zoom)
        self.preview_canvas.bind("<ButtonPress-1>", self.on_left_press)
        self.preview_canvas.bind("<B1-Motion>", self.on_left_drag)
        self.load_images()

    def load_images(self):
        file_paths = filedialog.askopenfilenames(filetypes=[
            (
                "Images",
                "*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.tif;*.tiff;*.gif;*.ico",
            )
        ])
        if not file_paths:
            self.root.destroy()
            return

        multi_frame_names = []
        for path in file_paths:
            try:
                img, metadata = load_image(path)
            except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
                messagebox.showerror("读取失败", f"{os.path.basename(path)}：{exc}")
                continue
            if metadata.get("n_frames", 1) > 1:
                multi_frame_names.append(os.path.basename(path))
            self.images.append({
                "path": path,
                "img": img,
                "metadata": metadata,
                "remove_color": None,
                "preview_blocks": [],
                "split_cache": None,
                "preview_cache": None,
            })

        if multi_frame_names:
            messagebox.showinfo(
                "多帧图片提示",
                "以下图片包含多帧，仅处理并输出第一帧，其余帧不会被保留：\n" + "\n".join(multi_frame_names),
            )

        self.populate_thumbnails()
        if self.images:
            self.btn_output_all.config(state=tk.NORMAL)

    def populate_thumbnails(self):
        for idx, data in enumerate(self.images):
            img = data["img"]
            h, w = img.shape[:2]
            max_thumb_size = 100
            scale = min(max_thumb_size/w, max_thumb_size/h)
            thumb_w, thumb_h = max(1, int(w*scale)), max(1, int(h*scale))
            im_pil = Image.fromarray(img).resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            imgtk = ImageTk.PhotoImage(im_pil)
            data["thumb"] = imgtk

            btn_frame = tk.Frame(self.scroll_frame)
            btn_frame.grid(row=idx, column=0, padx=5, pady=5, sticky="w")
            btn = tk.Button(btn_frame, image=imgtk, command=lambda i=idx: self.show_image(i))
            btn.pack(side=tk.TOP)
            label = tk.Label(btn_frame, text=os.path.basename(data["path"]), width=12, anchor="w")
            label.pack(side=tk.TOP)

    def current_data(self):
        if self.current_index is None:
            return None
        return self.images[self.current_index]

    def show_image(self, index):
        previous = self.current_index
        self.current_index = index
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.last_x = self.last_y = None
        self.pick_color_mode = False
        self.preview_canvas.config(cursor="")
        if previous is not None and previous != index:
            # 只保留当前图片的拼接预览，避免浏览多图后缓存无限增长。
            self.images[previous]["preview_cache"] = None

        color = self.images[index]["remove_color"]
        if color is None:
            self.color_preview.config(bg="white", text="未选色")
        else:
            self.color_preview.config(bg="#%02x%02x%02x" % tuple(color[:3]), text=str(color))
        self.display_current_image()

    def display_current_image(self):
        self.update_preview()

    def _clear_split_caches(self, data=None):
        targets = self.images if data is None else [data]
        for item in targets:
            item["split_cache"] = None
            item["preview_cache"] = None
            item["preview_blocks"] = []

    def activate_pick_color(self):
        if self.current_data() is None:
            return
        self.pick_color_mode = True
        self.preview_canvas.config(cursor="pencil")
        # 先显示原图，保证 Canvas 坐标和原始像素坐标一致。
        self.update_preview()

    def on_left_press(self, event):
        if self.pick_color_mode:
            if self.pick_color(event):
                self.pick_color_mode = False
                self.preview_canvas.config(cursor="")
                self.update_preview()
        else:
            self.start_drag(event)

    def on_left_drag(self, event):
        if not self.pick_color_mode:
            self.drag(event)

    def zoom(self, event):
        if self.current_index is None:
            return
        mouse_x = self.preview_canvas.canvasx(event.x)
        mouse_y = self.preview_canvas.canvasy(event.y)
        factor = 1.1 if event.delta > 0 else 0.9
        self.scale *= factor
        self.offset_x = factor * (self.offset_x - mouse_x) + mouse_x
        self.offset_y = factor * (self.offset_y - mouse_y) + mouse_y
        self.update_preview()

    def start_drag(self, event):
        self.last_x = event.x
        self.last_y = event.y

    def drag(self, event):
        if self.last_x is None or self.last_y is None:
            return
        dx = event.x - self.last_x
        dy = event.y - self.last_y
        self.offset_x += dx
        self.offset_y += dy
        self.last_x = event.x
        self.last_y = event.y
        self.update_preview(rebuild=False)

    def pick_color(self, event):
        data = self.current_data()
        if data is None:
            return False
        canvas_x = (self.preview_canvas.canvasx(event.x) - self.offset_x) / self.scale
        canvas_y = (self.preview_canvas.canvasy(event.y) - self.offset_y) / self.scale
        if not (0 <= canvas_x < data["img"].shape[1] and 0 <= canvas_y < data["img"].shape[0]):
            return False

        color = normalize_picked_color(data["img"][int(canvas_y), int(canvas_x)].tolist())
        skipped = 0
        if self.apply_all_var.get():
            for img_data in self.images:
                if not color_applies_to_image(color, img_data["img"]):
                    skipped += 1
                    continue
                img_data["remove_color"] = color
        else:
            data["remove_color"] = color
        # 颜色变化会让旧缓存失效。
        self._clear_split_caches()

        self.color_preview.config(bg="#%02x%02x%02x" % tuple(color[:3]), text=str(color))
        if skipped:
            messagebox.showinfo(
                "全局取色",
                f"所选颜色包含透明度，已跳过 {skipped} 张无 Alpha 通道的图片；这些图片的颜色未改变。",
            )
        return True

    def split_current(self):
        """返回当前图片的分割结果；结果只计算一次并随颜色变化失效。"""
        data = self.current_data()
        if data is None:
            return []
        cached = data.get("split_cache")
        if cached is None:
            cached = self.crop_split_internal(data["img"], data["remove_color"])
            data["split_cache"] = cached
            # 分割结果变化后，拼接预览也必须重建。
            data["preview_cache"] = None
        data["preview_blocks"] = cached
        return cached

    def preview_array(self, data):
        """缓存拼接后的预览原图；缩放、拖动不再重复 vstack。"""
        if self.pick_color_mode:
            return data["img"]
        blocks = self.split_current()
        if data.get("preview_cache") is None:
            if not blocks:
                data["preview_cache"] = data["img"]
            elif len(blocks) == 1:
                data["preview_cache"] = blocks[0]
            else:
                data["preview_cache"] = np.vstack(blocks)
        return data["preview_cache"]

    def crop_split_internal(self, img, remove_color, tolerance=50):
        return crop_split_internal(img, remove_color, tolerance)

    def _sync_scrollregion(self):
        """滚动区域跟随图像当前位置，拖动或缩放后滚动条仍能覆盖整张图。"""
        w, h = self.preview_size
        # Canvas 会把图像坐标取整，区域用 floor/ceil 取界，避免差一个像素盖不住图。
        self.preview_canvas.config(
            scrollregion=(
                math.floor(self.offset_x),
                math.floor(self.offset_y),
                math.ceil(self.offset_x + w),
                math.ceil(self.offset_y + h),
            )
        )

    def update_preview(self, rebuild=True):
        data = self.current_data()
        if data is None:
            return
        if not rebuild and self.preview_canvas.find_withtag("IMG"):
            self.preview_canvas.coords("IMG", self.offset_x, self.offset_y)
            self._sync_scrollregion()
            return

        img = Image.fromarray(self.preview_array(data))
        w, h = img.size
        display_w = max(1, int(w * self.scale))
        display_h = max(1, int(h * self.scale))
        img_resized = img.resize((display_w, display_h), Image.Resampling.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(img_resized)
        self.preview_canvas.delete("IMG")
        self.preview_canvas.create_image(self.offset_x, self.offset_y, anchor="nw", image=self.tk_img, tags="IMG")
        self.preview_size = (display_w, display_h)
        self._sync_scrollregion()

    def save_all(self):
        for data in self.images:
            if data["remove_color"] is None:
                messagebox.showerror("错误", f"{os.path.basename(data['path'])} 未选色！")
                return

        completed = []
        try:
            for data in self.images:
                blocks = data.get("split_cache")
                if blocks is None:
                    blocks = self.crop_split_internal(data["img"], data["remove_color"])
                    data["split_cache"] = blocks
                    data["preview_blocks"] = blocks
                completed.append(save_blocks(data["path"], blocks, data.get("metadata")))
        except Exception as exc:
            details = "已成功输出：\n" + "\n".join(map(str, completed)) if completed else "没有图片成功输出。"
            messagebox.showerror("输出失败", f"批量输出未完成。\n{exc}\n\n{details}")
            return

        messagebox.showinfo("完成", "所有图片已分别输出完成！")


def main():
    root = tk.Tk()
    ImageSplitterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
