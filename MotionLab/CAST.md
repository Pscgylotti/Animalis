# 角色、附件和 GLB 模型

在 `MotionLab` 目录执行命令。示例使用 `python`，Windows 也可以用 `py -3`。需要 Python 3.10 或更高版本，Blender 实测为 4.4.3。找不到 Blender 时请设置 `BLENDER` 环境变量。

## 先看一段合演

```sh
python motion.py catalog
python motion.py validate example/duo.json
python motion.py build example/duo.json --name Duo --out runs/duo --stills 1 35 52
python motion.py verify runs/duo/Duo.blend --report runs/duo
python motion.py glb runs/duo/Duo.blend runs/duo/Duo.glb
python motion.py verify runs/duo/Duo.glb --report runs/duo
python motion.py viewer runs/duo/Duo.glb runs/duo/player.html --report runs/duo --frame 35
```

用浏览器打开 `runs/duo/player.html`。先选择 Sola，再切到背面，关闭狐耳或尾巴观察挂点。拖动可旋转视角，滚轮缩放，方向键逐帧查看。网页内嵌动画模型，需要 WebGL 2，打开后可以断网使用。

「下载当前配置」保留可见角色与打开的附件，单人导出时把站位和朝向归零。下载的是 JSON，保留源动作路径。把它放回原配置目录，本例为 `example/`，再运行 `build` 即可。网页开关只切换现有网格。重建时会重新计算骨骼、原生耳朵和发型。网页旋转角度、缩放和播放速度只影响查看。

```sh
python motion.py render runs/duo/Duo.blend runs/duo/Duo.mp4
python motion.py review runs/duo/study.html --report runs/duo --actor Sola --movie runs/duo/Duo.mp4 --embed
```

`study.html` 用同一条时间轴显示成片、动作索引和骨骼。切换角色时保留当前帧。黄色关节表示附件。`build` 也会自动生成不含视频的 `review.html`，可以在同一目录放入同名 MP4。`viewer` 适合检查外观、挂点和站位，`review` 适合找动作和导出片段。

## Agent 可以选择的模型

| `model` | 来源 | 体型和外观 |
| --- | --- | --- |
| `sola` | 原创短发角色，默认模型 | `arm=1`、`leg=1`，可设 `headset` 与 `palette` |
| `kuri` | 原创小熊猫头部、面部和配色，使用双足身体 | 默认 `arm=0.88`、`leg=0.79`，不支持 Sola 的耳机 |
| `glb` | `asset` 指向兼容的单骨架 GLB | 用原模型的体型和蒙皮。示例 `indigo-base.glb` 是 Sola 的另一种造型 |

两种内置角色共用 64 根基础骨骼。`catalog` 返回机器可读的模型、允许的配色键、挂点、参数范围与默认值。`validate` 检查配置、VMD、相机与 GLB 文件结构，返回每个角色的实际参数。骨骼父级、静止位置和网格权重在 Blender 构建时复查。

单人沿用顶层字段。下列 JSON 另存为 `example/solo.json` 即可直接构建。

```json
{
  "title": "Sola / fox",
  "motion": "dance.vmd",
  "in": 645,
  "out": 794,
  "stage": "studio",
  "model": "sola",
  "profile": {"headset": false},
  "attachments": [
    {"type": "tail", "pattern": "fox", "segments": 8, "side": -1},
    {"type": "ears", "pattern": "snow", "follow": 1.1}
  ]
}
```

多人项目见 [duo.json](example/duo.json)、[swap.json](example/swap.json) 和 [reuse.json](example/reuse.json)。

- `actors` 支持 1–8 位角色。每位显式提供 `id` 和 `model`。ID 由英文字母开头，后续可用字母、数字、下划线或短横线，总长最多 24 个字符，忽略大小写后必须唯一。可以重复实例化同一个模型。
- 顶层 `motion` 决定共享时间轴。`in` 与 `out` 是含首尾的源帧，`rate` 控制采样速度。每位角色可覆盖 `motion` 并设置整数 `source_offset`。实际源帧为 `in + (Blender 帧号 - 1) × rate + source_offset`。起点不能为负，超出动作末尾会保持末帧。声轨和运镜共享主时钟。
- `x` 和 `y` 是舞台站位，单位为米。默认沿 X 轴间隔 1.96 米居中排列。`yaw` 是绕 +Z 轴的角度。镜像 `mirror`、`profile`、`edit`、`attachments` 和 `asset` 均写在各自角色内。使用 `actors` 时不要再把这些角色参数放在顶层。
- 单人默认 `island`，多人默认 `studio`。自带的 WAVEFILE 运镜针对单人。多人全身检查可省略 `camera` 或使用 `--study`。已指定的站位和舞步可能使角色相互遮挡，先渲染几个静帧确认。
- `profile.arm` 范围为 0.8–1.2，`profile.leg` 为 0.75–1.25。内置模型的 `profile.palette` 采用颜色键到一或两个 RGB 十六进制字符串的映射，每位角色独立。可参考 [indigo.json](example/indigo.json)。

## 附件

| 附件 | 挂点 | 主要参数 |
| --- | --- | --- |
| `tail` | `pelvis` 尾端 | `pattern` 选 `fox` 或 `rings`，`segments` 取 4–16，`length_m` 取 0.12–1.4，`radius_m` 取 0.008–0.28，`side` 取 -1 或 1 |
| `ears` | `head` 尾端 | 左右各 1 根骨骼。`pattern` 选 `fox`、`snow` 或 `night`，`size` 取 0.6–1.5，`spread_deg` 取 -15–30 |

`offset_m` 为静止姿势下相对挂点的 XYZ 偏移，单位为米，角色正面朝 -Y。`follow` 范围为 0–3，控制跟随幅度。尾巴读取骨盆转速和垂直速度，末端有更长的延迟。`follow=0` 时尾巴仍有基础摆动。耳朵根据头部转动和升降产生独立响应。两者都写入角色的 Blender Action，保存后无需运行脚本。

每个附件有独立 `id`，默认值为 `Tail` 和 `Ears`。同一角色装两条尾巴时，分别设置 `id`、`side` 和 `offset_m`。内置 Kuri 安装狐耳时会收起圆耳，Sola 会收起头顶的发束。GLB 中已建模的原生耳朵属于原网格，需要在源文件中处理。

以上是程序生成的跟随运动。没有全身碰撞、衣料或毛发模拟，极端长度、多个附件或快速转身时可能穿插。`verify` 检测骨架和时间轴，穿模和构图仍需目视检查。


## 复用模型文件

```sh
python motion.py glb runs/duo/Duo.blend runs/duo/Kuri.glb --actor Kuri
python motion.py verify runs/duo/Kuri.glb --report runs/duo
python motion.py glb runs/duo/Duo.blend runs/duo/Kuri-base.glb --actor Kuri --rest
python motion.py build example/reuse.json --name Swap --out runs/reuse --stills 1 25 45
python motion.py verify runs/reuse/Swap.blend --report runs/reuse
```

默认 GLB 保留合演站位。`--actor` 单独导出一位角色，移除舞台平移和偏航，保留舞步本身的位移。`--rest` 输出一位角色的静止模型，去掉动作和已标记的独立附件。`example/indigo-base.glb` 可从 `example/indigo-model.json` 构建后再用 `glb --rest` 生成。`reuse.json` 中的 Indigo 使用该模型和独立的动作时间偏移。

外部模型要使用 `"model": "glb"` 与相对项目 JSON 的 `asset`。请使用单文件 GLB、一个 skin、MotionLab 的 64 个同名基础关节和相同父级，各关节静止位置误差最多为 1 毫米。所有身体网格都要有规范化的蒙皮权重。请先应用形态键和额外变形。模型中的动作、场景和标记为独立附件的网格会被跳过。工程重新绑定身体网格，然后从 VMD 生成动作、安装本次指定的附件。

框架导出的模型内含体型系数。其他兼容资产若没有这些元数据，需显式填入正确的 `profile.arm` 和 `profile.leg`，缺省都为 1。体型必须与模型一致。保留内置色板和描边信息，普通材质与纹理在再次导出和网页预览中可能简化。建议先在 Blender 检查外观。

其他骨架可以先 `scan --list`，再按 [关节映射](example/sola-map.json) 读取动作供分析。扫描映射不会自动改造模型绑定。任意 VRM、PMX、Mixamo 骨架和四足模型尚不能直接作为这里的角色。

## 逐个检索和剪辑

```sh
python motion.py find turn --report runs/duo --actor Sola
python motion.py like 52 --report runs/duo --actor Kuri
python motion.py compare runs/duo --actor Kuri --reference runs/duo --reference-actor Sola --mirror
python motion.py cut 660 710 runs/take.json --recipe example/duo.json --actor Kuri --arm .92
python motion.py extract example/duo.json runs/duo/kuri.vmd --actor Kuri
python motion.py scan runs/duo/Duo.glb --armature "Sola | motion" --out runs/scanned
```

- `find`、`like`、`compare` 默认查第一位。`review --actor` 选择打开时显示的角色，仍可在页内切换。
- `cut` 修改全局区间和速度。多人项目修改体型、跟随或镜像必须指定 `--actor`，其他角色保留原参数。`extract` 需要指明导出哪一位，只包含 VMD 动作，附件关键帧保留在 Blender 和动画 GLB。
- `actors.json` 记录角色 ID、对象名、摆位、骨骼数量、附件、实际参数与 `report` 目录。第一位使用根目录，其余在 `actors/02` 等子目录。`motion.json`、`study.json`、`curves.npz` 使用角色局部空间。世界坐标为 `平移(x,y,0) × 绕Z轴旋转(yaw) × 局部位置`。
- 有附件时另写 `attachments.npz`，包含关节名、父级、静止检测点和逐帧位置，单位为米。每根附件骨骼使用头、尾和一个横向点检测扭转。`study.json` 的 `attachments` 提供毫米整数形式的端点。
- `verify` 默认复查全体。`reopen.json` 或 `glb-reimport.json` 报告每位角色的 16 个身体关节、根变换、时间边界、附件关节变形、长度和连接误差。单人 GLB 使用 `glb-reimport-角色ID.json`。Blender 帧从 1 开始，GLB 首帧时间为 0。制作时可用 `--every 5` 抽查，交付前应全帧复查。静止 GLB 用 `validate` 加一次带动作的构建检查。

## 编写附件或模型插件

1. 在 `project.schema.json` 的 `$defs` 声明参数、默认值和挂点，并将引用加入单人和 `actors[].attachments.items.oneOf` 两处。配置只能选择注册过的类型。
2. 参照 `tail.py` 或 `ears.py` 实现 `install(scene, arm, col, cfg)`。宿主已烘焙。`mounts.host_transforms` 给出每帧父骨变换，`mounts.add_bones` 按父子顺序创建新骨骼。关节名使用 `ATT.<id>.<局部名>`。坐标单位为米，`art.Geo` 的一个造型单位为 0.08 米。
3. 返回绑定在宿主上的单个网格，给所有新增骨骼设置对应顶点组。把四元数曲线写入宿主已有 Action，保留身体通道。需要分支时让各分支起点与父骨尾端重合，根挂点允许偏移。
4. 在 `characters.PARTS` 注册函数。新增内置模型则注册 `cast_config.MODELS` 和 `characters.MODELS`，更新两处模型枚举和色板。只有开发者安装的 Python 代码会被执行，JSON 不能指定脚本路径。
5. 运行 `python -m unittest discover -s tests -v` 和 `python tests/blender_smoke.py`。后者在临时目录实际构建双人和三人场景，检查 GLB 回读、拆分、静止模型复用和离线页面生成。

示例仅供非商业学习。舞蹈来自[かんな＠むーみん](https://www.nicovideo.jp/watch/sm12016176)，动作来自 [hino](https://www.nicovideo.jp/watch/sm13147122)。合演使用自制固定镜头，不含配乐。详见[完整署名和素材说明](credits.txt)。
