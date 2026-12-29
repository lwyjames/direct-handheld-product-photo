# 场景创拍

先定机位和握姿，再试一次换屏。

**[下载候选安装包 ZIP](https://github.com/lwyjames/direct-handheld-product-photo/raw/refs/heads/main/downloads/direct-handheld-product-photo-20261229-rc1.zip)**　·　**[工作流指导书](docs/workflow-guide.md)**

无需 GitHub 账号。下载后保留完整 ZIP。此包已做离线检查，ChatGPT 和 WorkBuddy 的实际导入均待验证。

### 1　选择你使用的平台

- [ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)　插件（Plugins）→ Skills → 添加（Add）→ 从电脑上传。确认来源可信，按提示选包，查看扫描结果。
- [WorkBuddy](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)　技能 → 添加技能 → 上传技能。导入后在“已安装”里确认已开启。

找不到上传入口，先确认账号权限。若平台不接受这个 ZIP，保留提示和文件名反馈给维护者。不用反复下载或手动改包。

### 2　第一次使用

新开对话，选择「场景创拍」。若只显示英文，找 `direct-handheld-product-photo`。发送下面这句，有调用提示时核对名称。

```text
通勤的人站在站台上，用右手拿手机查看下一班车。我想让观众先看清屏幕上的到站时间，再看到站台环境。请给我一个横版构图，说明机位、握姿、手机在画面中的大小，以及正式贴屏要准备的素材。先不生成图片。
```

### 3　第一次修改

在同一对话接着发。

```text
保持横版和右手持机。把视角移到右肩后方，让到站时间更醒目。拇指放在屏幕下方，不挡文字。先给我调整后的构图说明。
```

第一轮先看清到站时间，第二轮仍为右手持机，拇指不挡字。无需提供人物照片。

**练习素材**　[下载底图](https://github.com/lwyjames/direct-handheld-product-photo/raw/refs/heads/main/docs/practice/base.png) · [屏幕原图](https://github.com/lwyjames/direct-handheld-product-photo/raw/refs/heads/main/docs/practice/page.png) · [加蓝块的屏幕](https://github.com/lwyjames/direct-handheld-product-photo/raw/refs/heads/main/docs/practice/page-blue.png)

## 更多用法和本地运行说明

从一张授权照片和一张原生 UX 出发，保留前景、开孔与机框，复算每一版静态成图。也可以只用 [SKILL.md](SKILL.md) 做构图、拍摄建议与验收。

需要源码时，选 main 分支的 Code → Download ZIP。源码包和上面的单项候选包用途不同。仅阅读指导书或做文字练习，无需配置本地制作工具。

## 本地运行练习

将整个目录交给支持本地 Skill 的环境，保留相对路径。可先提问「想拍一张通勤时单手查路线的实景图。请先给读屏清晰的机位、要备的三类素材和验收点。」此步无需执行脚本或提供人物照片。

本地运算需 Python 3.10+、Node.js 22.12+ 与 npm。建议在隔离环境中从仓库根目录执行，首次安装依赖通常需要联网。先检查依赖和脚本，再运行自己信任的任务文件。

```sh
python3 -m pip install -r requirements.txt
npm install --ignore-scripts --include=optional
python3 examples/check.py work/first
```

最后一步现场生成几何测试卡、贴屏结果及复算报告，不需要产品图、网络、账号或其他 Skill。换新目录可重复运行。真实项目按[静态工具说明](references/static-tools.md)标定。例图坐标与阈值只适用于测试卡。

## 范围

脚本处理单平面 PNG，支持局修、视口拼接、透视、硬件保护、同页重投影及本地对比。多面产品、PSD 分层和人物摄影由使用者结合工具完成。图像生成服务、字体、摄影原片、产品素材和视频流程均不随附。敏感输入与输出留在仓库外。使用者自行核实来源与分享范围。

在 Windows 已启用的 Python 环境中，可将命令里的 `python3` 换成 `python`。要验证修改，请保留首版并换一个新的输出目录。

[更新记录](CHANGELOG.md) · [维护者 · 发行核查与复测示例](docs/release-checklist.md)
