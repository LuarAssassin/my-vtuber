# Azure Magus · UE 5.9 咏春预览

打开 [AzureMagus.uproject](AzureMagus/AzureMagus.uproject)，等编辑器载入 `/Game/AzureMagus/Preview/WingChun`。按 **Alt+P** 从固定机位循环播放，按 **Esc** 停止。也可以直接看 [8.5 秒实机录屏](wingchun-ue59.mp4)。

## 用 Codex 控制编辑器

在本仓库根目录打开 Codex。[项目配置](../.codex/config.toml) 把 `unreal-mcp` 指向 `http://127.0.0.1:8590/mcp`。服务由 UE 编辑器内的 [Epic Unreal MCP](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor) 提供。仅在编辑器运行时可用。这个实验性插件可以执行编辑器脚本，请只连接可信的本机客户端。

1. 在仓库根目录运行 `codex mcp get unreal-mcp` 检查项目配置。
2. 在编辑器启动完成后，请 Codex 通过 Unreal MCP 读取当前关卡。应返回 `/Game/AzureMagus/Preview/WingChun`。若原会话还没列出工具，在当前仓库新开会话重试。
3. 要查看工具，调用 `list_toolsets`，再用 `describe_toolsets` 或 `describe_tools` 查看参数。用 `call_tool` 调用具体工具。这个工程只启用了选定的编辑器、动画、蓝图和渲染工具集。

## 资产与验证

- [咏春 GLB](../vtuber-3d-wingchun/out/azure_magus_wingchun.glb) 经 Interchange 导入到 `/Game/AzureMagus/WingChun`。关卡中的 27 个骨骼网格共用同一个骨架和动画。机位名为 `PreviewCam`。
- 103 根骨骼名称与源文件一致，包含 12 根裙骨。UE 读到 54 个面部形态键。源文件中另两个键 `Fcl_ALL_Neutral` 和 `Fcl_EYE_Natural` 位移全零。片段使用的 7 条表情曲线均可读回。
- 预览关卡给 11 个材质槽加了独立遮罩材质覆盖，沿用原始贴图和 0.35 的透明裁切阈值。打开单独的网格资产时不会显示关卡里的覆盖。
- 录屏来自 UE 的游戏视口，已裁掉编辑器边框。播放时在三个时刻读取了各个网格的播放位置，各时刻均一致。当前演示使用预制动作，未接入直播面捕和麦克风。
