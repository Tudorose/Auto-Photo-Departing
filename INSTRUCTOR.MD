第一阶段（V2.0-1）——去除 OpenCV 读写
目标：程序功能完全不变。

这一阶段只替换底层读写方式。

完成后：
Tkinter
     │
Pillow读取
     │
NumPy
     │
（仍然保留原来的算法）
     │
Pillow保存PNG

这一阶段完成后：
- 去掉cv2.imdecode()
- 去掉cv2.imencode()
- 输出全部改为 PNG
- 画质完全无损
- GUI 完全保持一致
- OpenCV 仍然保留，只用于算法
这一阶段风险最低。
第二阶段（V2.0-2）——去除颜色空间转换
现在程序里有很多
cv2.cvtColor(...)


因为 OpenCV 是 BGR。

Pillow 是 RGB。

第二阶段统一改成 RGB。

这样以后整个程序只有一种颜色格式。

以后所有地方都是
R
G
B

不用再来回转换。

代码会少很多。
第三阶段（V2.0-3）——去除 inRange()
这一阶段开始真正删除 OpenCV。

把
cv2.inRange()

全部改成 NumPy：
(img>=lower)&(img<=upper)

这是速度最快的方法。
第四阶段（V2.0-4）——去除 findNonZero()
改成
np.where()

然后
min()
max()

计算矩形。

这样：
findNonZero
boundingRect

一起删除。

OpenCV 已经只剩一个作用。
第五阶段（V2.0-5）——彻底删除 OpenCV
这一步完成以后

删除
import cv2


整个项目依赖变成
Pillow
NumPy
Tkinter

真正意义上的纯 Python 图像处理器。
第六阶段（V2.1）——代码优化
不是增加功能，而是整理结构。

例如：

目前很多地方都有
self.images[self.current_index]

以后改成
current = self.current_data()

例如：

把
crop_split_internal()

拆成
find_background()

↓

crop_border()

↓

split_rows()

↓

save_blocks()