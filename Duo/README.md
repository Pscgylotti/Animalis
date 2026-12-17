# Animalis · Kuri 与 Sola

![第 35 帧合演](cover.jpg)

| 文件 | 内容 |
| --- | --- |
| [3D 角色预览](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-3D.html) | 下载 HTML 后离线打开。支持旋转、独舞、逐帧查看、切换三件附件与导出配置，需要 WebGL 2 |
| [动作研究室](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Review.html) | 内嵌视频，按角色切换骨架、检索动作、比较姿态和剪辑 |
| [MP4](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.mp4) | 1280 × 720，30 fps，5 秒，无音轨 |
| [Blender 工程](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.blend) | 两位角色、排练室、正面与背面镜头，以及可编辑关键帧 |
| [合演 GLB](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Animalis-Duo.glb) | 两套独立蒙皮，一条同步动画，保留左右站位 |
| [Kuri 单人](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Kuri.glb) · [Sola 单人](https://github.com/Pscgylotti/Animalis/raw/refs/heads/main/Duo/Sola.glb) | 居中导出，分别为 72 和 74 根骨骼，保留舞步位移与附件 |
| [配置](../MotionLab/example/duo.json) · [源码与手册](../MotionLab/CAST.md) | 把预览页下载的 JSON 放在 `MotionLab/example/` 即可重建 |

## 如何复查

合演来自 WAVEFILE 的第 645–794 源帧。Kuri 镜像演出，使用八节环纹尾巴。Sola 使用八节赤狐尾巴和两只可单独转动的耳朵。Blender 文件首帧是 1，GLB 首帧时间是 0。

在仓库根目录运行以下命令。默认检查所有帧。需要 Blender 4.4，实测 4.4.3。

```sh
python MotionLab/motion.py verify Duo/Animalis-Duo.blend --report Duo/analysis
python MotionLab/motion.py verify Duo/Animalis-Duo.glb --report Duo/analysis
python MotionLab/motion.py find turn --actor Sola --report Duo/analysis
```

[Blender 回读](analysis/reopen.json) · [GLB 回读](analysis/glb-reimport.json) · [角色索引](analysis/actors.json)

两位角色各检查 16 个身体关节，另检查 18 根附件骨骼的起点、末端和一个横向检测点。GLB 回读共 4,800 次身体关节检查与 8,100 次附件检测，最大误差分别低于 0.004 毫米和 0.008 毫米。这些结果用于判断保存、导出和读取的一致性，不衡量穿模或舞步风格。

## 模型复用

[换装示例](../MotionLab/example/reuse.json) 保留 Kuri 的身体与圆耳，移除尾巴。右侧从 [Indigo 静止 GLB](../MotionLab/example/indigo-base.glb) 载入兼容的 Sola 变体，重新挂接六节环纹尾巴和白色狐耳。它的源帧比 Kuri 提前 4 帧采样。

![从静止 GLB 载入并重新挂接附件的 Indigo](reuse.jpg)

本示例仅供非商业学习。舞蹈来自[かんな＠むーみん](https://www.nicovideo.jp/watch/sm12016176)，动作来自 [hino](https://www.nicovideo.jp/watch/sm13147122)。原创角色与固定镜头，未使用配乐或原视频。请保留[署名](../MotionLab/credits.txt)并遵守[动作素材说明](../MotionLab/example/vmds_readme_wavefile.txt)。
