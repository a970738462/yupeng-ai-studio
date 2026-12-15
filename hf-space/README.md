# HF Space 开源模型工作台

## 已接入的开源模型（真实推理，懒加载）

| Tab | 模型 / 服务 | 用途 | 显存/资源参考 | 许可 |
|---|---|---|---|---|
| 对话助手 | `Qwen/Qwen2.5-1.5B-Instruct` | 选品/内容对话 | BF16 权重约 3GB，量化后更低 | Apache-2.0 |
| 漫剧关键帧 | `black-forest-labs/FLUX.1-schnell` | 文生图、分镜首帧 | 约 12GB | Apache-2.0 |
| 漫剧片段 | `Lightricks/LTX-Video` | 轻量文生视频短样片 | 480p 短片段，帧数受限 | LTX 社区许可，商用前核对 |
| AI 配音（免费通道） | edge-tts（在线语音） | 中文/多语种 TTS，支持 `[S1]`/`[S2]` 角色对白 | CPU 可跑，不占 GPU | 在线服务条款，商用前核对 |
| AI 配音（外部通道） | OpenAI 兼容 `/audio/speech` | 接入外部 TTS API，密钥走环境变量 | CPU，不占 GPU | 以所选渠道条款为准 |
| 数字人口播 | SadTalker（接入位） | 照片+音频对口型 | 最低 4GB（256/batch1/关增强） | 见其仓库 LICENSE |

### 配音通道说明

- **edge-tts（默认免费）**：`tts_speech` 调在线语音合成，CPU 可跑。脚本里用 `[S1]`、`[S2]`、`[旁白]` 标注角色：S1 默认女声 `zh-CN-XiaoxiaoNeural`，S2 默认男声 `zh-CN-YunxiNeural`，旁白用下拉所选音色；多段由 pydub 合并（依赖系统 ffmpeg，缺失时回退保留首段）。
- **外部 TTS API**：OpenAI 兼容语音接口，请求 `{base}/audio/speech`，`Authorization: Bearer <key>`。未配置完整时通道返回提示，不会发请求。
- **本地音色克隆预留**：XTTS-v2 支持 6 秒参考音频克隆，但为 CPML **非商用**许可，且 Coqui 已停摆、无商用授权可购，仅作样片预留，未列入默认依赖；商用配音不要以它为准。

### 配音环境变量（Space → Settings → Variables/Secrets）

| 变量名 | 说明 | 示例 |
|---|---|---|
| `TTS_BASE_URL` | 外部 TTS API 前缀（OpenAI 兼容） | `https://api.siliconflow.cn/v1` |
| `TTS_API_KEY` | 外部 TTS API 密钥（放 Secrets） | `pk-...` |
| `TTS_MODEL` | 外部 TTS 模型名 | `FunAudioLLM/CosyVoice2-0.5B` |
| `TTS_VOICE` | 外部 TTS 音色（可选，缺省 `default`） | `FunAudioLLM/CosyVoice2-0.5B:alex` |

> 密钥只放 Space Secrets/环境变量，不进前端页面与公开仓库。免费/付费模型范围与限速以所选渠道后台为准。

### 切换图像模型（省显存）

编辑 `app.py` 顶部 `IMAGE_MODEL_ID`：
- 默认 `black-forest-labs/FLUX.1-schnell`（Apache-2.0，约 12GB）；
- 显存紧张改 `stabilityai/sdxl-turbo`（6~8GB，1~4 步；许可为 Stability RAIL，商用前核对）。

## 部署步骤（后台位置）

> 前置条件：免费个人账号需**邮箱已验证 + 注册满 30 天**，新建页才会出现可选中的 Gradio / ZeroGPU；新账号当前 Gradio/Docker 置灰（Paid），需等达标或升级 PRO。

1. 登录 Hugging Face → 右上角 **New → Space**。
2. 填写 Space 名；SDK 选 **Gradio**；硬件选 **ZeroGPU**（免费个人账号最多 2 个 ZeroGPU Space）。
3. 上传本目录 `app.py`、`requirements.txt` 到 Space 仓库（网页上传或 git push）。
4. 在 **Settings → Variables and secrets** 按上表配置外部 TTS 变量（用 edge-tts 免费通道可留空）。
5. 等待自动构建完成，点 **Restart**，用 `huggingface.co/spaces/你的名字/空间名` 访问。
6. 首次进入对话/出图 Tab 时会下载权重，等待加载完成即可。

## 已接入链路

- **漫剧片段**：`render_video` 走 LTXPipeline 文生视频，竖/横屏 480p、帧数受限；图生视频（I2V）可后续换 `LTXImageToVideoPipeline` 接入参考图。
- **AI 配音**：`tts_speech` 双通道。edge-tts 解析对白脚本、按角色分音色合成并合并；外部 API 通道按环境变量调 `/audio/speech`。

## 接入位说明

- **数字人**：在 `render_talker` 内接 SadTalker 权重与推理脚本，低显存参数已留好。
- **本地克隆 TTS**：XTTS-v2 预留接入位，非商用样片；商用需另选许可宽松的渠道。

## 限制

- ZeroGPU 按请求分配显卡，访客有每日免费时长配额；闲置休眠、有冷启动。
- 免费个人账号需邮箱验证且注册满 30 天，才能自建最多 2 个 ZeroGPU Space（以 HF 后台为准）。
- 仅适合离线短样片，**不能做 7×24 直播数字人**，也不适合批量出片。
- 商用前核对模型 LICENSE；Qwen2.5、FLUX.1-schnell 为 Apache-2.0，SDXL/LTX/数字人模型、XTTS-v2 与 edge-tts 在线服务各自条款不同。
