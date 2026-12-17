# MotionLab　动作研究室

一个可以交给 AI Agent 使用的本地 3D 动画框架。用 JSON 描述角色、动作区间、变速、校正和镜头，Python 负责读取与查询，Blender 负责建模、解算、生成可编辑工程和渲染。无需联网、API 密钥或 Blender 插件。

第一个样片选用 2010 年 hino 的 [WAVEFILE 动作配布视频](https://www.nicovideo.jp/watch/sm13147122)。角色 Sola、服装、骨架和海上电台舞台由代码生成。沿用了发布的舞步与短版配乐，并改编了 [doramata 的运镜版本](https://www.nicovideo.jp/watch/sm19168559)。原视频和角色模型未打包。示例仅供非商业学习，署名及使用条件见 [credits.txt](credits.txt) 与文末。

## 多角色与附件

[角色、附件和 GLB 模型指南](CAST.md) 包含完整命令、参数、数据格式和插件开发步骤。内置 Sola 与 Kuri 支持独立体型、镜像、站位、VMD 和动作起点。兼容的 GLB 可以重新绑定并换装。示例使用骨盆尾巴和头部狐耳，结果保存为可编辑的 Blender Action。

```powershell
py -3 motion.py catalog
py -3 motion.py validate example/duo.json
py -3 motion.py build example/duo.json --out runs/duo --name Duo
py -3 motion.py glb runs/duo/Duo.blend runs/duo/Duo.glb
py -3 motion.py viewer runs/duo/Duo.glb runs/duo/player.html --report runs/duo --frame 35
```

打开 `runs/duo/player.html` 可旋转模型、逐帧选择、切换角色或显示附件，下载当前组合的 JSON。用 `example/reuse.json` 可体验复用带蒙皮的 Indigo GLB。

## 先试一个动作

解压后进入含 `motion.py` 的目录。下面以 Windows PowerShell 为例。入口需要 Python 3.10 以上，仅使用标准库。其他系统或没有 Python 启动器时，将命令中的 `py -3` 换为 `python3` 或所用 Python 解释器的完整路径。

```powershell
py -3 motion.py inspect
py -3 motion.py find 双手靠拢 --limit 2
py -3 motion.py like 316 --limit 3
py -3 motion.py compare example/experiments/remix --ref-range 791 866
```

第 316 帧是双手合在胸前的近景。最接近的另一处是第 1120 帧。想研究整个动作，可在独立交付的 `动作研究室.html` 点击「找相似姿势」，再点第一张卡片。骨架上的黄色虚线显示原姿势。把镜头拖到侧面，可以看清手与胸口的距离。按 Home 回到开头，空格播放，左右方向键逐帧查看，Shift 加方向键跳 10 帧。

页面包含视频预览和动作数据。载入视频只会替换左侧播放源，适合选同一工程的高分辨率成片。页面不会从视频中推断骨骼。没有拿到独立页面时也可在本地生成带骨架的版本。

```powershell
py -3 motion.py review study.html
py -3 motion.py review with-film.html --movie ../WAVEFILE.mp4 --embed
```

第一条命令在同目录寻找 WAVEFILE.mp4，找不到时仍可旋转、检索和播放骨架。第二条把影片直接嵌入生成的 HTML，文件会较大。`studio.html` 是代码模板，请打开生成的网页。

## 生成自己的 Blender 工程

已实测 Blender 4.4.3 和 Windows。建议复现时使用同一版本，尤其是 Action 插槽和视频序列编辑器接口。Blender 自带 Python 和 NumPy。不需要向 Blender 安装库。命令会尝试在 PATH 及常见位置寻找 Blender，也可以显式指定。

```powershell
$env:BLENDER = "C:\Program Files\Blender Foundation\Blender 4.4\blender.exe"
```

如果已找到 Blender，无需设置此变量。每次实验用一个新输出目录，避免原有同名工程和报告被覆盖。

### 用几秒钟的片段验证

```powershell
py -3 motion.py build example/remix.json --name Remix --out runs/remix --stills 12 55 94 --percent 50
py -3 motion.py verify runs/remix/Remix.blend --report runs/remix
py -3 motion.py render runs/remix/Remix.blend runs/remix/Remix.mp4 --percent 50
py -3 motion.py compare runs/remix --ref-range 791 866
```

打开 `runs/remix/review.html`，它会自动寻找同目录的 `Remix.mp4`。本例截取 VMD 第 790–865 帧，按 0.65 倍速采样，手臂长度变为 92%，腿长变为 86%，使用固定全身镜头。共生成 116 帧，最后一个样本对应源帧 864.75。参考结果为 [变体短片](example/remix-preview.mp4) 和 [完整对齐报告](example/experiments/compare-remix.json)。

### 重新生成完整样片

将交付的 `WAVEFILE.blend` 放在解压得到的 MotionLab 目录旁。如果只有源码包，去掉 `--audio-from ../WAVEFILE.blend` 即可静音重建。

```powershell
py -3 motion.py build example/project.json --out runs/full --audio-from ../WAVEFILE.blend --stills 1 316 1120 2023 2718
py -3 motion.py verify runs/full/WAVEFILE.blend --report runs/full
py -3 motion.py render runs/full/WAVEFILE.blend runs/full/WAVEFILE.mp4
py -3 motion.py glb runs/full/WAVEFILE.blend runs/full/Sola.glb
py -3 motion.py verify runs/full/Sola.glb --report runs/full
```

- 工程内已有形体、蒙皮、64 根骨骼、表情、镜头、手指关键帧、舞台与原始配乐。打开后小键盘 0 进入相机视图，空格播放，F12 看当前帧的 EEVEE 渲染。默认使用轻量实体预览。需要看到骨架时，在视图右上角启用叠加显示。
- 想单独改舞步，在大纲视图选中 `Sola | motion`，进入姿态模式，再打开动作编辑器或曲线编辑器。镜头、骨骼和舞台使用普通关键帧，保存的工程不依赖运行中的脚本。备选相机为正面和侧面研究机位。
- 只看全身可在 `build` 后添加 `--study`，省略舞台用 `--plain`，略过动作报告用 `--no-analysis`。静帧比例由 `build --percent` 控制。视频比例由 `render --percent` 控制，支持 25、50、75、100。`render --range 299 329` 可只渲染 31 帧。
- 若 PATH 中有 FFmpeg，构建时会根据配乐频谱驱动舞台均衡器。没有 FFmpeg 时，舞台使用程序化节奏，配乐仍可打包。命令行渲染使用 Blender 内置编码器。独立交付的高质量影片从逐帧 PNG 编码，文件大小和压缩细节会有差别。
- GLB 有蒙皮和一个动画。描边、卡通明暗、舞台、镜头和音乐留在 Blender 工程里。GLB 的动画第一个采样时刻为 0 秒，最后一个为 2861/30 秒。影片还会显示末帧一个帧间隔。

## 让 Agent 创建新片段

```powershell
py -3 motion.py cut 790 865 runs/turn.json --front --leg .86 --arm .92 --rate .65 --follow 1.4
py -3 motion.py extract runs/turn.json runs/turn.vmd
py -3 motion.py extract runs/turn.json runs/mirror.vmd --mirror
py -3 motion.py init runs/mirror.vmd runs/mirror.json --title "Mirrored study"
py -3 motion.py build runs/mirror.json --out runs/mirror --name Mirror --stills 32 66
py -3 motion.py compare runs/mirror --ref-range 791 866 --mirror
```

`cut` 生成引用素材的新配置，并重写相对路径。`extract` 以 30 Hz 写出独立 VMD 2.0，保留角色骨骼、表情和 IK 开关，可左右镜像。它输出的是 Blender 校正前的角色轨道。相机、音乐、角色新比例、程序化发梢和材质仍由工程配置控制。逐帧重采样采用线性帧间曲线，原作者的稀疏关键帧编辑结构不会保留。

在动作研究室点「导出片段配置」也能获得 JSON。把文件放在源配置相同目录，例如 `example`。若没有选动作，默认选中当前镜头。相似检索卡片取匹配帧前后各 15 帧。时间线变速只影响浏览，导出窗口中的速度决定新工程采样。

### 换成自己的 VMD

```powershell
py -3 motion.py inspect assets/dance.vmd --tracks --frame 120
py -3 motion.py init assets/dance.vmd my/project.json --title "Practice" --camera assets/camera.vmd --audio assets/music.wav --audio-at 0
py -3 motion.py build my/project.json --out runs/mine --name Practice --stills 1 30 60
py -3 motion.py verify runs/mine/Practice.blend --report runs/mine
```

缺少镜头或音乐时删除对应参数。先看几帧，检查手部接触、鞋底、头部和出画情况。外来舞步可能需要调节标准站姿、体型或相机。

### 换造型

[Indigo 示例](example/indigo.json) 修改了发色、服装、耳机、头部角度和身材比例。这里是第 76 帧的渲染效果。

![Indigo 造型](example/indigo-preview.jpg)

```powershell
py -3 motion.py build example/indigo.json --out runs/indigo --name Indigo --stills 2 76 106
```

| JSON 字段 | 含义 |
| --- | --- |
| `motion` / `camera` / `audio` | 都相对于当前配置。动作必填，镜头和声音可选 |
| `in` / `out` | VMD 源帧，从 0 开始，包含首尾。允许超过最后关键帧以保持收尾 |
| `rate` | 每个输出帧推进的源帧数，允许 0.15 至 4。非 1 倍速默认静音 |
| `audio_at` | 音频起点的 VMD 帧号。WAVEFILE 为 160，即 5.333 秒 |
| `mirror` | 在导入时交换左右并反射位置、旋转和常见眨眼表情。相机保留原方向 |
| `profile.arm` / `profile.leg` | 手臂系数 0.8 至 1.2，腿长系数 0.75 至 1.25 |
| `profile.headset` / `profile.palette` | 耳机与发饰开关。通过 `art.PAL` 中的材质名设置基础色或基础色与暗部色，只改角色材质 |
| `edit.bounce` / `edit.follow` | 中心骨上下运动的幅度，以及头发与挂饰的跟随幅度 |
| `edit.rotation_deg` | 标准骨骼的 XYZ 附加旋转，单位度。例如 `{"head":[0,-4,3]}`。腿部 FK 可被 IK 重算 |
| `delivery` | 宽、高和采样数，舞台构图使用 16∶9 |
| `show_title` | 开关 WAVEFILE 专属片头。其他作品关闭此项 |

配置结构可参考 [project.schema.json](project.schema.json)。源帧与 Blender 帧的换算为 `source = in + (frame - 1) * rate`。每段输出的帧数为 `floor((out - in) / rate) + 1`。`find`、`like`、`compare`、静帧和渲染范围使用 Blender 的 1 起始帧号。`inspect --frame` 和 `cut` 使用 VMD 源帧。

## 分析已有 GLB 动画

如果只拿到带骨架的动画 GLB，使用 `scan` 可以跳过 VMD。此路径读取动画，生成骨架网页和动作索引。没有自动将陌生骨架转换为可重新绑定的 VMD。

```powershell
py -3 motion.py scan ../Sola-WAVEFILE.glb --list
py -3 motion.py scan ../Sola-WAVEFILE.glb --out runs/glb
py -3 motion.py find turn --report runs/glb
py -3 motion.py like 316 --report runs/glb
py -3 motion.py compare runs/glb
```

- 先用 `--list` 查看骨架、动作名及帧范围。多骨架或多动作时指定 `--armature` 和 `--action`，每次分析一个骨架及其动作。`--range` 用导入的 Action 在 30 fps 下的实际帧号。交付的 GLB 从 0 开始。
- 其他模型复制 [sola-map.json](example/sola-map.json)，将 22 个点映射到自己的骨骼，命令增加 `--map my-map.json`。每项可用骨骼名表示骨头起点，或用 `["骨骼名", dx, dy, dz]` 给出骨架静止坐标系下相对骨头起点的偏移。先旋转到 Blender 的 Z 向上坐标系再测量。`scale` 是世界长度到米的倍率，`facing` 是静止朝前方向。删掉 `facing` 可用两侧髋关节估算朝向。
- 陌生骨架的鞋底高度由踝部和脚尖的低分位估计。若素材全程悬空、坐着、踩不同高度的地面，接触标签会偏差。GLB 路径只提取 22 个点，不读取脸部曲线、十指弯曲、镜头切换与配乐。此时研究页可以保存当前帧姿势数据。
- 同一输出目录中的 `landmarks.npz` 为原始米制坐标，`study.json` 为适合 Agent 和浏览器的毫米整数数组。查看扫描结果请打开 `review.html`，默认左侧播放另一视角的骨架。

## 如何判断动作保留得好不好

`find` 按动作类别或中文标签查找可重叠的时间区间。`like` 将骨盆朝向对齐，比较 14 个关节点、前后各 4 帧邻域和双脚接触状态。有手指曲线时额外比较十指弯曲。距离越小越像。`compare` 对齐两个报告中的片段，去除平移、朝向和骨段长度，用动态时间规整（DTW）比较 15 段方向。默认每段最多取 360 个样本，通过 `--samples` 和 `--window` 可调整，`--full` 返回全部对齐点。

| 本例检查 | 结果与范围 |
| --- | --- |
| 动作来源 | 14,160 个骨骼键、1,279 个表情键。配套摄影机经改编有 70 个键 |
| 分段 | 29 个相邻帧切点划分为 30 个镜头。9 类规则检测到 144 段可重叠动作 |
| 重开 .blend | 2,862 帧 × 16 关节，最大位置误差约 0.00493 毫米。两只鞋的实体网格均未低于地面 |
| GLB 回读 | 同样逐帧检查 16 个关节，最大约 0.02085 毫米。Khronos glTF 校验器零错误、零警告 |
| 变体 | 76 帧与变速后 116 帧对齐，平均骨段方向差 1.124°，双脚接触状态一致率 97.414% |
| 镜像 | 先还原左右再对齐，平均骨段方向差 1.071°。未还原时约 16.969° |

位置误差衡量文件保存后是否保留解算出的动作。方向误差衡量两份轨迹的相近程度。这些数值都没有衡量视频像素相似度或视觉美感。脚底检查不覆盖全身穿插，接地也不保证水平方向完全无滑动。示例中，镜头在 Blender 第 464–478 帧从鞋部上摇，脸部中心短暂出画。

## 代码与数据入口

| 模块 | 用途 |
| --- | --- |
| `motion.py` / `vmd.py` | 命令入口、VMD 2.0 读写、日文名称、贝塞尔插值、四元数插值与镜像 |
| `solver.py` / `bake.py` | A 姿态骨架、腿部双骨 IK、鞋底约束、面部控制、骨骼局部坐标和 Action |
| `art.py` / `dancer.py` | 几何放样、材质、人物、服装、蒙皮 |
| `stage.py` / `titles.py` | 舞台、电平柱、片头图形 |
| `cast_config.py` / `characters.py` / `skin_asset.py` | 角色配置、模型工厂和兼容的 GLB 网格 |
| `mounts.py` / `tail.py` / `ears.py` | 挂点变换、骨链、蒙皮和附件动作 |
| `viewer.py` / `viewer.html` / `player.js` | 打包可离线查看的 3D 动画与角色开关 |
| `build.py` / `render.py` / `export_glb.py` | 组装工程、渲染、导出 |
| `metrics.py` / `scan_glb.py` / `compare.py` | 轨迹、分类、镜头和跨速度对比 |
| `check_blend.py` / `check_glb.py` | 在新的 Blender 进程中检查保存结果 |
| `studio.html` | 离线动作研究页模板 |

`example/analysis` 已含完整报告，可以直接查询。`motion.json` 保存动作、镜头和质量报告。`skeleton.json` 描述父子关系、静止头尾和日文源骨名。`study.json` 提供关节名、父级和每帧 22 个 xyz 点及 12 项信号。`curves.npz` 需用 NumPy 打开，包含米制轨迹、局部增量旋转 WXYZ、偏移、缩放和接触。旋转在角色骨架坐标轴中表示，写入 Blender 前要经过 `bake.Channels` 的静止基变换。

```powershell
py -3 -m unittest discover -s tests -v
```

## 范围与来源

这是面向标准日文 MMD 人形骨骼的简易适配器。预设支持本例常见的骨骼、脚趾 IK、手指、眨眼、口型和头发跟随。原动作的左右袖子专用通道未套用，外套随手臂蒙皮。未知附加骨、复杂物理、任意 PMX 绑定、正交 VMD 镜头与从单目 MP4 反推动作均不在当前实现中。动作索引和相似检索使用确定性算法，没有训练神经网络。

- 动作 [hino / sm13147122](https://www.nicovideo.jp/watch/sm13147122) 源自 [かんな＠むーみん的舞蹈](https://www.nicovideo.jp/watch/sm12016176)。见 [动作使用说明](example/vmds_readme_wavefile.txt)。
- 音乐为 [ラマーズP / WAVEFILE 短版](https://piapro.jp/t/T2Ol)，见 [音频说明](example/audios_readme.txt)。源码包未附独立音轨，声音在另交的工程和影片中。
- [doramata 的镜头](https://www.nicovideo.jp/watch/sm19168559) 经 Takahiro 修改，本例再调整片头、焦距、低角度构图和结尾。仅附修改后的 JSON，见 [摄影机说明](example/vmds_readme_wavefile_camera.txt) 和 [改编说明](example/vmds_readme.txt)。
- 参考资产取自 [three.js r171 MMD 示例](https://github.com/mrdoob/three.js/tree/r171/examples/models/mmd)。[示例程序](https://github.com/mrdoob/three.js/blob/r171/examples/webgl_loader_mmd_audio.html) 中采用 160 帧配乐延迟。素材各有自己的许可，见 [总说明](example/Readme.txt) 和 [许可说明](example/LICENSE)。请保留署名，商业使用先获得权利人许可，摄影机禁止用于成人内容。

