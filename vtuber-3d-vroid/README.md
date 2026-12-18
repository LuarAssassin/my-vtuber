# Azure Magus · VRoid Studio 版

当前交付对应第 14 轮。可先看[原画、基线与当前脸部对照](qa/qa_vroid_identity.png)。优先检查 [六格表情](qa/qa_vroid_macro.png)、[五区验收](qa/qa_vroid_acceptance.png)、[全身转面](qa/qa_vroid_turnaround.png)、[冬装细节](qa/qa_vroid_navy_detail.png) 和 [Studio 实拍](qa/qa_vroid_studio_live.png)。[六轮验收记录](qa/SPRINT.md) 说明视觉取舍和验证范围。

## 使用

在本目录运行以下命令。启动器在本机 5178 端口运行 Vite，已安装依赖时无需联网。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-studio.ps1
```

打开 [Studio](http://127.0.0.1:5178/)，或在 OBS 中使用 [象牙白透明源](http://127.0.0.1:5178/?obs=1&bg=transparent&cam=bust&outfit=ivory) 和 [冬季深蓝透明源](http://127.0.0.1:5178/?obs=1&bg=transparent&cam=bust&outfit=navy)。用 1–8 切换表情，O 换装，H 隐藏控制栏。录制仅包含 WebGL 人物画布和输入音轨，洋馆背景与控制面板均不进入录屏。摄像头、麦克风和配音文件由用户主动开启。媒体模型与 WASM 位于本机。

- [Blender 工程](blender/azure_magus_vroid.blend) 包含象牙白默认着装和打包的 Winter、TieWinter 备用材质。切换时把 Atelier_Ivory、Atelier_Tie 的材质依次替换成这两个材质。保留 T 姿势作为绑定基准。
- 象牙白 [VRM](blender/azure_magus_vroid.vrm) 和 [GLB](blender/azure_magus_vroid.glb)。
- 冬季深蓝 [VRM](blender/azure_magus_vroid_navy.vrm) 和 [GLB](blender/azure_magus_vroid_navy.glb)。
- Studio 对 GLB 实施运行时着色、透眉、放松站姿与动态发丝。VRM 使用 MToon、标准骨骼视线和五条弹簧骨链。外部软件的灯光、姿势和描边效果会随宿主变化。

## 复现

环境使用 Blender 5.3、Windows PowerShell、Python 3、NumPy、Pillow、Playwright Chromium、Node、FFmpeg 和 FFprobe。安装 Node 依赖可在 studio 目录运行 `npm ci`。保留 base 内的原模以及上级目录的三张参考图。打开 Studio 后在第二个终端执行下列命令。执行会重新生成当前模型和顶层验收图，归档轮次使用不同名称。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\rebuild.ps1 -Maps -Pass local
```

仅重建和校验可加 `-NoQA`。脚本会提取 A 模原始 UV 纹理、建立材质和曲面、打包双套模型、复开工程、对照原模重塑后的坐标检查全部 56 个面部形态键的位移、执行扩展校验与前端构建。实拍使用 `scripts/qa.py`，独立 VRM 加载、模拟媒体与视频解码用 `scripts/runtime.py`。诊断专页 `studio/check-vrm.html` 仅供开发服务器验证。

## 许可和用途

源模型为 VRoid 的 AvatarSample_A。按照 [Pixiv 样例使用条件](https://vroid.pixiv.help/hc/en-us/articles/4402394424089)，可基于样例创作和商用，须遵守限制，包括不得作为 CC0 分发、不得收费转售未修改的样例素材。保留 base、work 和锁定图供内部制作使用。衍生 VRM 元数据暂按作者本人使用、允许商业用途、允许修改、禁止再分发设置。正式对外发布前由权利人确认作者署名、角色参考、背景及授权范围。

模型验证使用 [VRM 1.0 规范](https://github.com/vrm-c/vrm-specification/tree/94e82dd346fa6cf0337c4421728640e5252dd38e/specification)、[Khronos glTF 基础 schema](https://github.com/KhronosGroup/glTF/tree/main/specification/2.0/schema) 和 Pixiv three-vrm。基础 schema 中的 material.textureInfo.schema.json 以 VRM 引用名 textureInfo.schema.json 保存。
