# Azure Magus · 第 09–14 轮验收

当前交付取第 14 轮。建议先看[按瞳距近似对齐的脸部对照](qa_vroid_identity.png)、[六格特写](qa_vroid_macro.png)和[直播实拍](qa_vroid_studio_live.png)。脸部对照从原图和两轮 Rest 截取，只做裁切和等比缩放。五张主表均来自浏览器实时渲染，保留第 08 轮的机位、角度和输入。

## 六轮复查

每轮都重新生成贴图和 Blender 工程，导出两套 GLB 与 VRM，复开工程，构建 Studio 并重拍五张表。逐轮对照象牙白、冬季深蓝和三视图，表内记录当轮发现和后续取舍。目录内同时保留日志、源画面和资产哈希。[跨轮校验](sprint-check.json)记录 30 张图的 SHA-256。

| 轮次 | 视觉复查 | 同轮实拍 |
| --- | --- | --- |
| 09 | 调整眼眶和下颌，压低眉弓，减淡腮红，接入 Joy。两个笑脸都能读出笑意。眼裂压窄过多，唇边暗痕明显，直播距离闭眼线偏轻。 | [特写](pass-09/qa_vroid_macro.png) · [验收](pass-09/qa_vroid_acceptance.png) · [转面](pass-09/qa_vroid_turnaround.png) · [冬装](pass-09/qa_vroid_navy_detail.png) · [直播](pass-09/qa_vroid_studio_live.png) |
| 10 | 恢复部分眼高和银灰虹膜层次，改细发辫并退让鬓角。洋馆降曝光、柔化背景后人物更清晰。正面手臂张得过宽，侧面一根描线悬空。 | [特写](pass-10/qa_vroid_macro.png) · [验收](pass-10/qa_vroid_acceptance.png) · [转面](pass-10/qa_vroid_turnaround.png) · [冬装](pass-10/qa_vroid_navy_detail.png) · [直播](pass-10/qa_vroid_studio_live.png) |
| 11 | 收回手臂，去掉悬线，加入省道、袖褶、领边厚度、镂空胸针和不等宽裙褶。腰头与衣身相交，袖褶偏糊，颈后残留原始贴图阴影。 | [特写](pass-11/qa_vroid_macro.png) · [验收](pass-11/qa_vroid_acceptance.png) · [转面](pass-11/qa_vroid_turnaround.png) · [冬装](pass-11/qa_vroid_navy_detail.png) · [直播](pass-11/qa_vroid_studio_live.png) |
| 12 | 收净腰头和袖口，重绘颈影，加入中央交叠发束、笑肌抬升和元音过渡。手掌受颈部调色影响，袖褶呈横带。 | [特写](pass-12/qa_vroid_macro.png) · [验收](pass-12/qa_vroid_acceptance.png) · [转面](pass-12/qa_vroid_turnaround.png) · [冬装](pass-12/qa_vroid_navy_detail.png) · [直播](pass-12/qa_vroid_studio_live.png) |
| 13 | 分离颈部和手部材质，袖褶改为收尖形，增加外侧散发，调整 U 的舌位与唇部投影。等瞳距比较发现虹膜下缘太平，蝴蝶结缺少层次。 | [特写](pass-13/qa_vroid_macro.png) · [验收](pass-13/qa_vroid_acceptance.png) · [转面](pass-13/qa_vroid_turnaround.png) · [冬装](pass-13/qa_vroid_navy_detail.png) · [直播](pass-13/qa_vroid_studio_live.png) |
| 14 | 收整下颌转折，调整瞳孔、虹膜下缘、眼尾、静态唇线和蝴蝶结织纹。低角度笑眼、单眼眨眼、半闭眼及正侧口型可区分。近看刘海分束和侧面轮廓仍比原画硬。 | [特写](pass-14/qa_vroid_macro.png) · [验收](pass-14/qa_vroid_acceptance.png) · [转面](pass-14/qa_vroid_turnaround.png) · [冬装](pass-14/qa_vroid_navy_detail.png) · [直播](pass-14/qa_vroid_studio_live.png) |

## 技术证据

- [源文件起始哈希](sprint-base-before.json)与[结束哈希](sprint-base-after.json)三份均相同。[五个交付文件](assets.sha256.json)中四个运行时文件已与 Studio 构建目录及 5178 端口 HTTP 实际返回内容逐个对比。
- [Blender 复开](blender.json)核对了 27 个网格、26 张打包图像、静止骨骼和四个笑脸预设。工程内的 Expression previews.py 可在文本编辑器中运行，show 支持 rest、happy、smile、happy_A、happy_E。保存时所有表情归零，直播手臂姿态只在 Studio 生效。
- [面部复核](native-face.json)保留 2,054 个顶点、3,158 个三角面、源 UV 和 56 个形态键的名称与顺序。重塑作用于基础形状及各键的绝对坐标。相对原始样例，静态坐标单分量最大调整 8.625 mm，形态键位移单分量最大调整 5.178 mm。按原模加同一重塑函数核对全部三角形角点，导出位移最大残差小于 0.00018 mm。两套 VRM 另由 three-vrm 逐键渲染，见[象牙白](azure_magus_vroid_native56.png)和[深蓝](azure_magus_vroid_navy_native56.png)。
- [格式校验](validation.json)覆盖四个运行时文件。各 142,764 个三角面，glTF 零错误、零警告。两套 VRM 1.0 主体、弹簧骨和 MToon schema 均零错误。每套有 54 个人形骨骼映射、14 个预设、56 个自定义表情、5 条弹簧链。
- [构建日志](build.log)和[Playwright](playwright.json)记录构建成功，画面测试无控制台错误、页面异常或失败请求。相同 A 输入下，happy、smile 和追踪 smile=1 的 RGBA 帧逐像素相同。[笑容](pass-14/happy_A.png) · [AA 侧面](pass-14/aa_profile.png) · [OH 侧面](pass-14/oh_profile.png) · [U 侧面](pass-14/ou_profile.png)
- [运行测试](runtime.json)在 Radeon 780M 上测得浏览器预览 58.82 FPS。OBS 透明源画布角落和身体中心的 alpha 分别为 0 和 255。[合成配音录制](alpha_audio.webm)使用 1280 × 720 VP9 和 Opus，119 帧，按原始包时间戳计算 59.54 FPS。逐帧解码后角落 alpha 为 0–2，身体为 255。
- 构建有 Vite 主包体积提示。Blender 导出日志含重复采样器提示。模拟媒体测试保留了 MediaPipe 初始化 INFO 和两条运行库警告。未在 OBS 主程序或真人面捕中做现场验收。头身骨架保留原比例，视觉变化来自发量与脸部造型。极近侧面仍有多边形转折，裙摆没有步行布料模拟。视觉评价为制作自检，未取得独立复评分数。

