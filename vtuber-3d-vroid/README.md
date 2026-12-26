# Azure Magus · 星盘造型

双击[本地看片页](qa/atelier/index.html)即可看片、拖动新旧对照滑块，并可切换透明视频的底色。页面与素材放在同一目录，无需启动服务。也可直接打开 [14.4 秒人物短片](qa/atelier/showcase.mp4) 和 [3.8 秒竖屏送星](qa/atelier/star.mp4)。两条短片都来自本机工作室，使用程序动作和模拟视线，无音轨。[新旧版同机位](qa/atelier/comparison.png)与[同一组模拟面捕](qa/atelier/compare.mp4)均为左旧右新。

[![送星、近景和表情](qa/atelier/actions.png)](qa/atelier/REVIEW.md)

## 在本机体验

在本目录运行下方命令。工作室已运行时直接[打开并播放送星](http://127.0.0.1:5178/?action=cast)。启动器使用本地依赖，只有缺少 Vite 时才执行 `npm ci`，缓存目录在本工程内。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-studio.ps1
```

| 想看什么 | 操作 |
| --- | --- |
| 发夹亮起，星盘在掌心成形，眨眼送出 | 按 **T**。星盘近景、半身机位会自动给手势留出位置 |
| 招手、思考、加油、鞠躬 | **W**、**E**、**R**、**Y**，按 **Q** 回到待机 |
| 换表情、换衣服、干净画面 | **1–8** 选表情，**O** 切换深蓝和象牙白，**H** 收起面板 |
| 用鼠标试驱动 | [开启跟随](http://127.0.0.1:5178/?cam=portrait&follow=1)，移动控制视线和头颈，移出画布回中。按住左键拖动可检查侧面和背面 |
| 面捕或语音 | 手动开启设备。正视镜头并放松半秒后点「正脸校准」。面捕接管后会关闭鼠标跟随。短暂丢脸会先保持再回中。清晰发声时由音频优先控制五种口型 |
| 录带声音的动作 | 先载入配音，点「播放并自动录制」。首次录制会用独立色块预热编码器约半秒，正式开始后播放文件，结束自动保存 WebM。麦克风请在录制前开启 |
| 调整直播输出 | [星盘近景透明源](http://127.0.0.1:5178/?obs=1&bg=transparent&cam=portrait) 或 [半身透明源](http://127.0.0.1:5178/?obs=1&bg=transparent&cam=bust)。加 `&reframe=0` 固定机位，`&gift=0` 关闭星盘特效，`&outfit=ivory` 切换象牙白 |

独立 OBS 浏览器源有自己的动作、面捕和设备状态。要录当前页面正在表演的人物，可直接用工作室录制或在 OBS 捕获当前窗口。工作室内录保存人物画布、粒子与已接入的声音，页面背景和控制栏不入镜。首次播放或录制前确认浏览器保存位置，媒体文件优先选 E 盘，其次 D 盘。实际帧率与透明通道支持取决于浏览器、画面尺寸、设备和播放器。

## 模型与素材

- [深蓝 VRM 1.0](studio/public/model/atelier/azure_magus_vroid_navy.vrm) 和 [象牙白 VRM 1.0](studio/public/model/atelier/azure_magus_vroid.vrm) 均包含新发型、结带、胸针和发夹。两者各有 54 个标准人形骨骼映射、56 个原生表情、14 个预设和 10 条弹簧链。
- [打包的 Blender 工程](blender/atelier/azure_magus_vroid.blend) 和 [GLB](studio/public/model/atelier/azure_magus_vroid.glb) 保留绑定基准姿态。工作室复用 GLB，通过 `studio/public/textures/atelier` 的四张服装贴图切换两套配色。
- [方形封面](qa/atelier/cover.png)、[竖屏封面](qa/atelier/vertical-cover.png)、[近景肖像](qa/atelier/portrait.png)、[造型角度](qa/atelier/turns.png) 和 [1080 方形透明 WebM](qa/atelier/star-cutout.webm) 可用于本机剪辑和排版。透明 WebM 需要播放器支持 VP9 Alpha。
- 直播光照、眼睛反射、自动构图、动作编排和掌心星盘由 WebGL 工作室实现。外部 VRM 查看器使用各自的 MToon 渲染、灯光和驱动。本轮保留原有 UE 工程和基础模型。

## 版本与复现

[前版星盘造型](http://127.0.0.1:5178/?edition=original&cam=face&outfit=navy) 与 [基础造型](http://127.0.0.1:5178/?look=classic) 仍可访问。[前版 Blender 工程](blender/azure_magus_vroid.blend)、[旧版模拟面捕](qa/portrait-motion.mp4)、[原型对照](qa/qa_vroid_identity.png)、[旧版记录](qa/SPRINT.md) 和 `scripts/rebuild.ps1` 保留给前版。新版校验详见[验收记录](qa/atelier/REVIEW.md)。

新版构建使用本机 Blender 5.3、PowerShell、Python 3、NumPy、Pillow、Playwright、Edge、Node 24、FFmpeg 和 FFprobe。保留目录中的 `base/AvatarSample_A.vrm`、`tex` 原始贴图、`studio/node_modules`。只需启动预览时无需重建。

```powershell
# 只重建新版、重新打开模型、校验并构建前端，可用 -Blender 指定路径
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\atelier.ps1

# 在工作室已启动时，加做六视图、浏览器验证、手势扫描和短片打包
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\atelier.ps1 -Stills -Clips
```

`-Browser` 单独启用浏览器验证与动作构图扫描，`-Clips` 包含 `-Browser`。浏览器检查只在本机运行，录屏测试用合成测试音。当前成品目录是 `qa/atelier`，中间输出留在 `work`。单测可在 `studio` 中用 `node --test tests/*.test.mjs` 重跑，`node validate.mjs --atelier` 校验已导出的模型。

## 许可和用途

源模型为 VRoid 的 AvatarSample_A。按照 [Pixiv 样例使用条件](https://vroid.pixiv.help/hc/en-us/articles/4402394424089)，可基于样例创作和商用，须遵守限制，包括不得作为 CC0 分发、不得收费转售未修改的样例素材。保留 base、work 和锁定图供内部制作使用。衍生 VRM 元数据暂按作者本人使用、允许商业用途、允许修改、禁止再分发设置。正式对外发布前由权利人确认作者署名、角色参考、背景及授权范围。

模型验证使用 [VRM 1.0 规范](https://github.com/vrm-c/vrm-specification/tree/94e82dd346fa6cf0337c4421728640e5252dd38e/specification)、[Khronos glTF 基础 schema](https://github.com/KhronosGroup/glTF/tree/main/specification/2.0/schema) 和 Pixiv three-vrm。基础 schema 中的 material.textureInfo.schema.json 以 VRM 引用名 textureInfo.schema.json 保存。
