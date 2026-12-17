# MotionLab 的 Agent 操作入口

从 `motion.py --help` 与 `project.schema.json` 开始。命令都在本目录运行。Windows 示例用 `py -3`。Blender 的路径可以放进环境变量 `BLENDER`。`README.md` 提供中文说明和素材归属。

## 选择角色并安装附件

- 先用 `py -3 motion.py catalog` 列出模型与可用挂点。复制 [双人配置](example/duo.json) 或 [GLB 换装](example/reuse.json)，路径按配置所在目录解析。运行 `py -3 motion.py validate example/duo.json`。能否正确绑定需由 Blender 实际构建确认。
- 用 `py -3 motion.py build example/duo.json --name Duo --out runs/duo --stills 1 35 52`。每轮使用独立目录。打开 `actors.json` 查看角色、骨架和报告位置。检索、比较、修改单个角色或提取动作时显式传 `--actor ID`，对比另一个角色时用 `--reference-actor ID`。
- `glb runs/duo/Duo.blend runs/duo/Duo.glb` 导出合演，追加 `--actor Sola` 可单独导出居中角色，再追加 `--rest` 得到可复用的静止 GLB。用 `verify` 分别检查 .blend 与带动作的 .glb，报告目录均为 `--report runs/duo`。
- `check-review runs/duo/Duo.blend --report runs/duo --percent 50` 自动检测角色碰撞、附件穿地/穿腿、脚部滑步、姿态跳变与镜头出画，将 `inspector` 遥测写入 `check-review.json` 并为每个问题时间点导出 1 张纯净 `finding_frames/frame_XXXX.png`。不传 `.blend` 时可直接做纯 Python 几何检查。
- `viewer runs/duo/Duo.glb runs/duo/player.html --report runs/duo --frame 35` 生成角色与附件开关。侧面和背面都检查一遍。查阅 [CAST.md](CAST.md) 了解绑定要求、插件入口和三角色回归测试。兼容骨架以外的 GLB 先做动作分析，避免承诺自动改绑。

## 读懂素材

1. 对 VMD 使用 `py -3 motion.py inspect example/dance.vmd --tracks --frame 315`，确认源帧、命名、表情和 IK。已有 GLB 时用 `py -3 motion.py scan model.glb --list` 查看骨架和动作。其他骨架根据 `example/sola-map.json` 建立自己的映射，然后用 `scan model.glb --map my-map.json --out runs/reference`。
2. 示例已有 `example/analysis`。自有 VMD 可以用 `init dance.vmd my/project.json` 创建配置，再用 `build my/project.json --name Study --out runs/reference --plain --mute` 生成初始报告。查询自有报告时附加 `--report runs/reference`。
3. 先检索 `find clasp` 或 `find turn`，再选 `peak` 用 `like 316` 对比重复动作。需要更细的时间序列时读取 `study.json` 的 `keys`、`tracks` 及所选帧，避免把整份轨迹送入上下文。

## 由参考动作生成变体

- 先决定要保留的特征，例如脚步、动作顺序、手势或音乐节拍。仅改变必要的体型、机位和速度。
- 报告的 `first / peak / last` 从 1 开始。`cut` 接受从 0 开始的原始 VMD 帧，换算公式是 `source_start + (f - 1) * rate`。区间包含首尾，速度改变后采样数也会变。
- `py -3 motion.py cut 790 865 runs/variant.json --front --rate .65 --leg .86 --arm .92 --follow 1.4`。自有项目追加 `--recipe my/project.json`。可以在输出 JSON 中继续改 `profile.palette`、`mirror`、`edit.rotation_deg`。
- `py -3 motion.py build runs/variant.json --out runs/v1 --name Study --stills 1 32 55 94 116 --percent 50`。先查看静帧，重点检查肢体遮挡、足部、指尖与构图。每轮使用新的输出目录。
- `py -3 motion.py verify runs/v1/Study.blend --report runs/v1`，然后 `py -3 motion.py compare runs/v1 --ref-range 791 866`。自有参考需指定 `--reference runs/reference`。有意做镜像时加 `--mirror`。比较指标的解释见 README。
- `py -3 motion.py render runs/v1/Study.blend runs/v1/Study.mp4 --percent 50`，打开 `runs/v1/review.html` 对照。需交给其他角色时可用 `extract runs/variant.json runs/v1/clip.vmd`。需要动画模型时用 `glb runs/v1/Study.blend runs/v1/Study.glb`。
- 交付时分别说明参考来源、保留内容、修改内容、实测结果和局限。既有视频若无源动作或骨架，本框架无法从 MP4 推断 3D 轨迹。示例的作者、使用条件见 `credits.txt`。

