# 场景创拍工作流指导书

2026-12-29 更新 · 适配公开版 [2cdcf85a](https://github.com/lwyjames/direct-handheld-product-photo/tree/2cdcf85af38eb8b1d10c71ee28218a4116ec059e) · [更新记录](../CHANGELOG.md)

从想让观众看清的细节出发，确定机位、手势与构图。已有实拍图时，可把界面贴到手机上，保留机框、前摄、手部遮挡和现场光影。最终交付可以是一张静态成图，也可以包含供后续换屏的分层母版。

## 第一次使用 · 先做一张拍摄计划

不需要先找人物照片。复制这段请求即可开始。

> 通勤的人在站台上单手查看下一班车。我想让观众先看清屏幕上的到站时间，再看到站台环境。请给我一个横版构图，说明机位、握姿、手机在画面中的大小，以及正式贴屏要准备的素材。先不生成图片。

**核对结果**　建议应具体到能摆出姿势。例如从持机一侧的肩后稍高处取景，让视线指向屏幕，到站时间避开拇指，保留足够的环境识别信息。场景照片、界面原稿与遮挡依据应分开列出。

## 第一次修改

> 仍用刚才的机位和画幅，只把屏幕上的到站时间由 8 分钟换成 5 分钟。先列出需要替换的源文件、必须保留的区域和检查点。

有实图时，先取得更新后的同尺寸纯屏图，再从原始母版贴入。新旧版并排查看，时间之外的文字、手指、开孔、边框和场景应保持原貌。只有成图时先确认能否取得底图及蒙版。

## 用测试卡完成一次真实贴屏

仓库自带测试卡生成脚本。完成[依赖准备](../README.md)后，在仓库根目录用空闲路径运行下列命令。已有 `work/first` 时请为本轮命令统一换一个目录名。

```sh
python3 examples/check.py work/first
```

| 打开什么 | 应看到什么 |
|---|---|
| `work/first/base.png` | 待贴屏的底图，顶部有开孔，右侧有遮挡块 |
| `work/first/page.png` | 原生界面测试卡，有红色标记和黑色条纹 |
| `work/first/first/still.png` | 测试卡贴入屏幕，开孔和前景仍在最上方 |
| `work/first/again.json` | 从保存的输入复算，并与首次结果对照的检查记录 |

### 换一次图，验证旧版仍在

让助手按以下要求处理测试卡，或把下面的 Python 代码另存为仓库根目录的 `change_card.py`。练习只在 `work/first` 中增加文件。换过目录名时也要修改代码里的路径。

> 给白底测试卡的右下留白处加一个蓝方块，保留其余标记、开孔和遮挡。使用新任务文件、从底图重新合成，另存第二版。

```python
from pathlib import Path
import json
from PIL import Image, ImageDraw

root = Path("work/first")
page = Image.open(root / "page.png").convert("RGB")
ImageDraw.Draw(page).rectangle((130, 290, 149, 309), fill="#1667C5")
with (root / "page-v02.png").open("xb") as f:
    page.save(f, format="PNG")
job = json.loads((root / "job.json").read_text(encoding="utf-8"))
job.update(id="T02", ux="page-v02.png")
with (root / "job-v02.json").open("x", encoding="utf-8") as f:
    json.dump(job, f, ensure_ascii=False, indent=2)
```

```sh
python3 change_card.py
node scripts/still.cjs build work/first/job-v02.json work/first/second
python3 scripts/audit_still.py work/first/second > work/first/second-qa.json
```

比较 `first/still.png` 与 `second/still.png`。蓝块应只出现在第二版屏内右下方。测试卡的蓝块原始尺寸为 20 × 20 像素，贴屏采样会在边缘产生一圈过渡像素。开孔、遮挡和其余图案应保持不变。独立复核结果看 `second-qa.json`。两版刻意不同，不能用要求逐像素相同的复算检查判定换图成功。

## 换成真实项目

1. 提供已获授权的原始照片、目标机型的无框纯屏图、画幅和输出尺寸。标出发光区四角、圆角、开孔与手指遮挡。字标、铰链或机身细节需还原时另提供相应依据。
2. 冻结底图、可替换的屏幕、前景和光影。按[静态工具说明](../references/static-tools.md)重新标定，测试卡坐标和阈值只适用于练习。
3. 先检查整图的构图、握姿和光影，再按原尺寸看四角、前摄、指尖、细字及开合边缘。高分辨率版本从原照片和纯屏原稿重算，保留每版的输入记录。
4. 明确哪些层能替换。冻结为同页复算的输入只能还原同一页面和位置。换页需要可替换的原始母版。保留工程与检查记录，按交付范围提供成图。

## 常见问题与依赖

- **无图能做什么？** 可先做拍摄方案。实际贴屏需要一张可信底图和无框原稿，测试卡仅演示几何关系。
- **为什么脚本通过还要看原图？** 它能检查几何与选定测点。握持是否自然、字形是否清楚、光影是否可信仍要判断。
- **能自动分解折叠双平面或 PSD 吗？** 本地脚本处理单平面 PNG。多平面、PSD 图层与人物摄影另行制作。运行需要 Python 3.10+、Pillow、NumPy、SciPy、Node.js 22.12+、npm 和 sharp。版本以仓库依赖清单为准。

[分层与回源](../references/layers.md) · [摄影与修订](../references/production.md) · [验收](../references/acceptance.md) · [返回说明](../README.md)
