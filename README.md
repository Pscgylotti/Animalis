# Animalis · MotionLab

在 Blender 里用 JSON 和 Python 制作、分析与复用 3D 角色动画。第一个示例用 [hino 发布的 WAVEFILE 舞步](https://www.nicovideo.jp/watch/sm13147122)，在原创角色 Sola 和海上电台舞台上重建了短版舞蹈。

## 新示例 · Kuri 和 Sola

[![Kuri 的环纹尾巴与 Sola 的赤狐尾巴和狐耳](Duo/cover.jpg)](Duo/)

[下载离线 3D 预览](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-3D.html) · [观看 5 秒合演](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.mp4) · [下载 Blender 工程](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.blend) · [下载双人 GLB](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.glb) · [角色与插件指南](MotionLab/CAST.md)

把 HTML 下载到电脑后用支持 WebGL 2 的浏览器打开。选择 Sola，切到背面，试着关掉狐耳或尾巴。可下载当前角色组合的 JSON，放回 `MotionLab/example/` 用 Blender 重建。也可[打开动作研究页](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Review.html)，在同一帧切换两人的骨骼和动作索引。

内置 Sola、小熊猫 Kuri，以及兼容 MotionLab 双足骨架的 GLB 模型入口。每个角色可以指定自己的体型、站位、VMD、时间偏移、镜像和附件。[模型换装示例](MotionLab/example/reuse.json) 从单独的 GLB 载入 Indigo，再装上六节环纹尾巴和白色狐耳。[单人文件与校验报告](Duo/) 也可独立下载。

```sh
cd MotionLab
python motion.py catalog
python motion.py validate example/duo.json
python motion.py build example/duo.json --name Duo --out runs/duo
python motion.py glb runs/duo/Duo.blend runs/duo/Duo.glb
python motion.py viewer runs/duo/Duo.glb runs/duo/player.html --report runs/duo --frame 35
```

## WAVEFILE 完整单人示例

![WAVEFILE 的 Blender 片头、手势近景、舞步和收尾动作](WAVEFILE-preview.jpg)

| 文件 | 用途 |
| --- | --- |
| [三栏动作对照短片](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/MotionLab-transfer.mp4) | 同一段舞步分别使用原运镜、调整身体比例和镜像动作 |
| [完整 MP4](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/WAVEFILE.mp4) | 1920 × 1080，30 fps，95.4 秒，含配乐 |
| [离线动作研究室](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/动作研究室.html) | 下载 HTML 后用浏览器打开，内嵌预览视频，可旋转骨架、逐帧对照、查找相似姿势和导出片段配置 |
| [Blender 工程](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/WAVEFILE.blend) | 含绑定、舞台、镜头、关键帧和内嵌音乐，已在 Blender 4.4.3 验证 |
| [带动画的 GLB](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Sola-WAVEFILE.glb) | 独立舞者，64 根骨骼，使用简化材质 |
| [MotionLab 源码包](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/MotionLab.zip) | 仅下载框架、VMD、分析数据和示例，含可复用的 Indigo 静止 GLB |

## 运行

[源码](MotionLab/) · [中文手册](MotionLab/README.md) · [Agent 操作指南](MotionLab/AGENTS.md) · [Agent Skills](skills/) · [工程配置](MotionLab/example/project.json)

进入 `MotionLab` 目录（或在仓库根目录执行 `pip install -e .` 后直接使用 `animalis` 命令），需要 Python 3.10 或更高版本。前两条查询命令只需 Python 标准库。构建、校验与渲染支持 Blender 4.4 LTS 至 5.2 LTS，找不到可执行文件时将环境变量 `BLENDER` 指向它。

```sh
cd MotionLab
python motion.py find turn
python motion.py like 316
python motion.py build example/remix.json --name Remix --out runs/remix --stills 12 55 94
python motion.py verify runs/remix/Remix.blend --report runs/remix
python motion.py check-review runs/remix/Remix.blend --report runs/remix
```

在 Windows 上也可用 `py -3` 代替 `python`。`check-review` 会自动检测多人碰撞、附件穿地/穿腿、脚部滑步、姿态跳变与相机出画，给每条问题附上结构化 `inspector` 遥测并渲染对应的 `finding_frames/*.png` 供 Agent 或人工复查。仓库根目录已提供标准 Agent Plugin 清单（`plugin.json`、`.agents/plugins/marketplace.json`、`.claude-plugin/`、`gemini-extension.json` 与 `skills/`）。在动作研究室跳到第 316 帧，点击「找相似姿势」即可对比第 1120 帧的合手动作。

## 素材说明

动作源为 hino 的 VMD，舞蹈参考 [かんな＠むーみん](https://www.nicovideo.jp/watch/sm12016176)，音乐为 [ラマーズP 的 WAVEFILE 短版](https://piapro.jp/t/T2Ol)，运镜在 [doramata](https://www.nicovideo.jp/watch/sm19168559) 和 Takahiro 的基础上改编。角色、服装、骨架与舞台由框架生成。工具还支持分析已有的带骨骼 GLB，其他骨架需要关节映射。当前版本没有从 MP4 反推骨骼的功能。

本示例用于非商业学习。请保留署名，使用或再分发前查看[完整署名](MotionLab/credits.txt)、[素材许可说明](MotionLab/example/Readme.txt)、[舞蹈动作](MotionLab/example/vmds_readme_wavefile.txt)、[音乐](MotionLab/example/audios_readme.txt)和[摄影机限制](MotionLab/example/vmds_readme_wavefile_camera.txt)。

