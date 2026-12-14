# HF Space 开源模型工作台

## 已接入的开源模型（真实推理，懒加载）

| Tab | 模型 / 服务 | 用途 | 显存/资源参考 | 许可 |
|---|---|---|---|---|
| 对话助手 | `Qwen/Qwen2.5-1.5B-Instruct` | 选品/内容对话 | BF16 权重约 3GB，量化后更低 | Apache-2.0 |
| 漫剧关键帧 | `black-forest-labs/FLUX.1-schnell` | 文生图、分镜首帧 | 约 12GB | Apache-2.0 |
| 漫剧片段 | `Lightricks/LTX-Video` | 轻量文生视频短样片 | 480p 短片段，帧数受限 | LTX 社区许可，商用前核对 |
| AI 配音 | edge-tts（在线语音） | 中文/多语种 TTS 出 MP3 | CPU 可跑，不占 GPU | 在线服务条款，商用前核对 |
| 数字人口播 | SadTalker（接入位） | 照片+音频对口型 | 最低 4GB（256/batch1/关增强） | 见其仓库 LICENSE |

### 切换图像模型（省显存）

编辑 `app.py` 顶部 `IMAGE_MODEL_ID`：
- 默认 `black-forest-labs/FLUX.1-schnell`（Apache-2.0，约 12GB）；
- 显存紧张改 `stabilityai/sdxl-turbo`（6~8GB，1~4 步；许可为 Stability RAIL，商用前核对）。

## 部署步骤（后台位置）

> 前置条件：免费个人账号需**邮箱已验证 + 注册满 30 天**，新建页才会出现可选中的 Gradio / ZeroGPU；新账号当前 Gradio/Docker 置灰（Paid），需等达标或升级 PRO。

1. 登录 Hugging Face → 右上角 **New → Space**。
2. 填写 Space 名；SDK 选 **Gradio**；硬件选 **ZeroGPU**（免费个人账号最多 2 个 ZeroGPU Space）。
3. 上传本目录 `app.py`、`requirements.txt` 到 Space 仓库（网页上传或 git push）。
4. 等待自动构建完成，点 **Restart**，用 `huggingface.co/spaces/你的名字/空间名` 访问。
5. 首次进入对话/出图 Tab 时会下载权重，等待加载完成即可。

## 已接入链路

- **漫剧片段**：`render_video` 走 LTXPipeline 文生视频，竖/横屏 480p、帧数受限；图生视频（I2V）可后续换 `LTXImageToVideoPipeline` 接入参考图。
- **AI 配音**：`tts_speech` 调 edge-tts 合成 MP3，可选中文/英文音色与语速。

## 接入位说明

- **数字人**：在 `render_talker` 内接 SadTalker 权重与推理脚本，低显存参数已留好。

## 限制

- ZeroGPU 按请求分配显卡，访客有每日免费时长配额；闲置休眠、有冷启动。
- 免费个人账号需邮箱验证且注册满 30 天，才能自建最多 2 个 ZeroGPU Space（以 HF 后台为准）。
- 仅适合离线短样片，**不能做 7×24 直播数字人**，也不适合批量出片。
- 商用前核对模型 LICENSE；Qwen2.5、FLUX.1-schnell 为 Apache-2.0，SDXL/LTX/数字人模型与 edge-tts 在线服务各自条款不同。
