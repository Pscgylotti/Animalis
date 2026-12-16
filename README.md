# Animalis · MotionLab

在 Blender 里用 JSON 和 Python 制作、分析与复用 3D 角色动画。第一个示例用 [hino 发布的 WAVEFILE 舞步](https://www.nicovideo.jp/watch/sm13147122)，在原创角色 Sola 和海上电台舞台上重建了短版舞蹈。

![WAVEFILE 的 Blender 片头、手势近景、舞步和收尾动作](WAVEFILE-preview.jpg)

## 先看效果

| 文件 | 用途 |
| --- | --- |
| [三栏动作对照短片](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/MotionLab-transfer.mp4) | 同一段舞步分别使用原运镜、调整身体比例和镜像动作 |
| [完整 MP4](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/WAVEFILE.mp4) | 1920 × 1080，30 fps，95.4 秒，含配乐 |
| [离线动作研究室](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/动作研究室.html) | 下载 HTML 后用浏览器打开，内嵌预览视频，可旋转骨架、逐帧对照、查找相似姿势和导出片段配置 |
| [Blender 工程](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/WAVEFILE.blend) | 含绑定、舞台、镜头、关键帧和内嵌音乐，已在 Blender 4.4.3 验证 |
| [带动画的 GLB](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Sola-WAVEFILE.glb) | 独立舞者，64 根骨骼，使用简化材质 |
| [MotionLab 源码包](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/MotionLab.zip) | 仅下载框架、VMD、分析数据和示例，约 3.5 MB |

## 运行

[源码](MotionLab/) · [中文手册](MotionLab/README.md) · [Agent 操作指南](MotionLab/AGENTS.md) · [工程配置](MotionLab/example/project.json)

进入 `MotionLab` 目录，使用 Python 3.10 或更高版本。前两条查询命令只需 Python 标准库。后两条命令需要 Blender，找不到可执行文件时将环境变量 `BLENDER` 指向它。

```sh
cd MotionLab
python motion.py find turn
python motion.py like 316
python motion.py build example/remix.json --name Remix --out runs/remix --stills 12 55 94
python motion.py verify runs/remix/Remix.blend --report runs/remix
```

在 Windows 上也可用 `py -3` 代替 `python`。在动作研究室跳到第 316 帧，点击「找相似姿势」即可对比第 1120 帧的合手动作。

## 素材说明

动作源为 hino 的 VMD，舞蹈参考 [かんな＠むーみん](https://www.nicovideo.jp/watch/sm12016176)，音乐为 [ラマーズP 的 WAVEFILE 短版](https://piapro.jp/t/T2Ol)，运镜在 [doramata](https://www.nicovideo.jp/watch/sm19168559) 和 Takahiro 的基础上改编。角色、服装、骨架与舞台由框架生成。工具还支持分析已有的带骨骼 GLB，其他骨架需要关节映射。当前版本没有从 MP4 反推骨骼的功能。

本示例用于非商业学习。请保留署名，使用或再分发前查看[完整署名](MotionLab/credits.txt)、[素材许可说明](MotionLab/example/Readme.txt)、[舞蹈动作](MotionLab/example/vmds_readme_wavefile.txt)、[音乐](MotionLab/example/audios_readme.txt)和[摄影机限制](MotionLab/example/vmds_readme_wavefile_camera.txt)。

