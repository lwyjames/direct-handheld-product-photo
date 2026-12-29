# 场景创拍 · 发行前指导书核查清单

每次准备发布时，将下列检查结果写入本次发行记录。涉及使用方式的修改，与说明和示例一同提交。仅改实现细节时，记录不影响使用方式的依据。

## 指导书写给使用者

正文只写使用者需要关注的步骤。逐段判断“读完这段，使用者需要做什么决定或动作？” 保留材料准备、可复制的提问、需要选择或确认的事项、修改反馈、结果验收及遇到问题时的下一步。

- [ ] 助手自行完成的步骤默认省略。只在影响用户选择、等待或验收时，用一句话说明结果。
- [ ] 能用一句话说明的操作，不要求读者填表、维护编号、手算参数、手改文件或运行命令。技术复现、依赖安装和内部检查放在维护资料。
- [ ] 至少有一个从首次提问到第一次修改的连贯例子。读者能判断改对没有，知道材料不足时能先做到哪一步。

## 先核对变更

- [ ] 对照上一个公开提交和本次差异，检查输入与授权、默认行为、命令参数、外部依赖、输出、验收标准、旧版迁移七项。
- [ ] 对每项变化注明影响的章节。同步 [README](../README.md)、[工作流指导书](workflow-guide.md)、相关专题和[更新记录](../CHANGELOG.md)，按实际情况更新适配版本。
- [ ] 从 README 进入指导书，以普通使用者的身份检查任务目标、所需素材、首次提问、关键选择、第一次修改、期望结果、验收和问题处理。验证链接、文件名、大小写和示例命令。
- [ ] 在新目录使用可公开复现的材料，保留旧结果。检查无私人链接、账号路径、敏感数据或缺少授权的资源。

## 本仓库的回归练习

在空目录生成测试卡，核查首次贴屏与复算，再用第二份任务换图。确认首版未被覆盖，开孔与前景未改变。

## 记录结果

| 变更与受影响的使用步骤 | 指导书章节或无需修改的原因 | 实测环境和输入 | 预期与实际结果 | 未验项与影响 |
|---|---|---|---|---|
| 每项变更填写一行 | 记录可定位的章节 | 记录版本与样例 | 通过、失败或未测 | 写明范围 |

- [ ] 处理错误命令、断链、内容冲突和不应公开的材料后复测。将脚本结果、人工检查和外部平台实测分开记录。
- [ ] 发布后按提交号从远端回读文件，复查 README 入口、指导书、更新记录及改动范围，记录最终提交号和上一可用版本。

---

## 维护者复测资料

本节供维护者在仓库根目录复现练习。使用独立副本和新的输出目录，普通使用者可直接按前面的指导书提问。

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

- **能自动分解折叠双平面或 PSD 吗？** 本地脚本处理单平面 PNG。多平面、PSD 图层与人物摄影另行制作。运行需要 Python 3.10+、Pillow、NumPy、SciPy、Node.js 22.12+、npm 和 sharp。版本以仓库依赖清单为准。

## 新手入口和候选包复核

- [ ] 用未登录 GitHub 的窗口从首页下载单项 ZIP，确认大小和摘要与 [下载清单](https://github.com/lwyjames/direct-handheld-product-photo/blob/main/downloads/README.md) 一致，能找到指导书和练习。
- [ ] 解压后顶层只有 `direct-handheld-product-photo`，下一层直接包含 SKILL.md 和配套文件。排除仓库设置与 downloads 目录，勿重复压入旧包。此包保留源码的显示与调用配置。
- [ ] 用空白账号分别验证 ChatGPT 和 WorkBuddy，记录平台、版本、账号权限、上传提示、名称、启用状态和实际调用证据。用首页原题先试一次，再在同一对话只改一处，记录用时和偏差。不能仅凭本地加载或相似回答判定通过。
- [ ] 每次修改指导书、示例或能力后，重新检查题面、资源、依赖和安装包。变更包名并更新首页、校验值及验收状态。仅对已实测的平台说明兼容性。
