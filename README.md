# 场景创拍

从一张授权照片和一张原生 UX 出发，保留前景、开孔与机框，复算每一版静态成图。也可以只用 [SKILL.md](SKILL.md) 做构图、拍摄建议与验收。

**[工作流指导书](docs/workflow-guide.md)**　先试构图，再用随附的测试卡换一次屏。

## 第一次尝试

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
