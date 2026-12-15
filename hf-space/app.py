"""
HF Space 开源模型工作台（ZeroGPU / Gradio）

已接入真实开源模型（懒加载，首次调用才下载权重）：
  1. 对话助手：Qwen/Qwen2.5-1.5B-Instruct（Apache-2.0，GPU 推理）
  2. 漫剧关键帧：black-forest-labs/FLUX.1-schnell（Apache-2.0，文生图）
     —— 显存紧张时可切换为 stabilityai/sdxl-turbo（6~8GB，许可见其 RAIL）
  3. 漫剧片段：Lightricks/LTX-Video（轻量开源文生视频，短样片）
  4. AI 配音：
     - edge-tts（中文/多语种 TTS，CPU 可跑，调在线语音服务，免费兜底）
     - 外部 OpenAI 兼容 TTS API（环境变量配置，未配置则回退说明）

保留接入位（重模型，免费额度仅适合短样片）：
  5. 数字人口播：SadTalker 照片+音频对口型
  6. 本地音色克隆 XTTS-v2：CPML 非商用样片预留，未列入默认依赖

注意：ZeroGPU 按请求分配、有每日时长配额；本 Space 不能做 7×24 直播数字人。
"""

import os
import re
import tempfile
import torch
import gradio as gr

# ===== 模型 ID 与全局缓存 =====
CHAT_MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
# 图像模型：默认 FLUX.1-schnell（Apache-2.0，约 12GB 显存）；省显存可换 "stabilityai/sdxl-turbo"
IMAGE_MODEL_ID = "black-forest-labs/FLUX.1-schnell"
IMAGE_IS_TURBO = IMAGE_MODEL_ID == "stabilityai/sdxl-turbo"
# 视频模型：LTX-Video 轻量蒸馏；如显存/额度紧张可在 HF 页确认更小的蒸馏 revision
VIDEO_MODEL_ID = "Lightricks/LTX-Video"

# 配音可选语音（edge-tts）；中文优先，其余为多语种示例
VOICE_CHOICES = [
    "zh-CN-XiaoxiaoNeural",   # 女 · 温暖亲切
    "zh-CN-YunxiNeural",      # 男 · 年轻自然
    "zh-CN-YunyangNeural",    # 男 · 新闻播报
    "zh-CN-XiaoyiNeural",     # 女 · 知性优雅
    "en-US-JennyNeural",      # 女 · 英文
    "en-US-GuyNeural",        # 男 · 英文
]

# 漫剧角色默认音色：S1 女声 / S2 男声；旁白用下拉所选音色
ROLE_VOICE = {
    "S1": "zh-CN-XiaoxiaoNeural",
    "S2": "zh-CN-YunxiNeural",
}

# 外部 OpenAI 兼容 TTS（Space 环境变量配置；未配置完整时该通道不可用，回退提示）
TTS_BASE_URL = os.environ.get("TTS_BASE_URL", "").strip()
TTS_API_KEY = os.environ.get("TTS_API_KEY", "").strip()
TTS_MODEL = os.environ.get("TTS_MODEL", "").strip()
TTS_VOICE = os.environ.get("TTS_VOICE", "").strip()

_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
_CACHE = {}


def _chat_model():
    """懒加载对话模型，返回 (tokenizer, model)。"""
    if "chat" not in _CACHE:
        from transformers import AutoModelForCausalLM, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(CHAT_MODEL_ID)
        model = AutoModelForCausalLM.from_pretrained(
            CHAT_MODEL_ID,
            torch_dtype=torch.bfloat16,
            device_map="auto",
        )
        _CACHE["chat"] = (tokenizer, model)
    return _CACHE["chat"]


def _image_pipe():
    """懒加载文生图流水线。"""
    if "image" not in _CACHE:
        from diffusers import AutoPipelineForText2Image

        dtype = torch.bfloat16 if _DEVICE == "cuda" else torch.float32
        pipe = AutoPipelineForText2Image.from_pretrained(IMAGE_MODEL_ID, torch_dtype=dtype)
        pipe = pipe.to(_DEVICE)
        _CACHE["image"] = pipe
    return _CACHE["image"]


def _video_pipe():
    """懒加载 LTX 文生视频流水线。"""
    if "video" not in _CACHE:
        from diffusers import LTXPipeline

        dtype = torch.bfloat16 if _DEVICE == "cuda" else torch.float32
        pipe = LTXPipeline.from_pretrained(VIDEO_MODEL_ID, torch_dtype=dtype)
        pipe = pipe.to(_DEVICE)
        _CACHE["video"] = pipe
    return _CACHE["video"]


# ===== 1. 对话助手（真实开源 LLM）=====
def chat_reply(message, history, system_prompt, max_new_tokens, temperature):
    if not message.strip():
        return ""
    try:
        tokenizer, model = _chat_model()
        # history 为 Gradio messages 格式，按 user/assistant 还原
        messages = [{"role": "system", "content": system_prompt}]
        for turn in history:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": message})

        text = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = tokenizer(text, return_tensors="pt").to(model.device)
        out = model.generate(
            **inputs,
            max_new_tokens=int(max_new_tokens),
            do_sample=True,
            temperature=float(temperature),
            top_p=0.9,
        )
        reply = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
        return reply.strip() or "（模型未返回内容，请换个问法）"
    except Exception as e:
        return f"对话模型加载或推理失败：{type(e).__name__}: {e}"


# ===== 2. 漫剧关键帧（真实开源文生图）=====
def generate_image(prompt, negative, width, height, steps, seed):
    if not prompt.strip():
        return None, "请输入画面提示词。"
    try:
        pipe = _image_pipe()
        generator = torch.Generator(device=_DEVICE).manual_seed(int(seed))
        kwargs = {
            "prompt": prompt,
            "negative_prompt": negative or "",
            "width": int(width),
            "height": int(height),
            "generator": generator,
        }
        if IMAGE_IS_TURBO:
            # SDXL-Turbo：guidance_scale=0，1~4 步
            kwargs["num_inference_steps"] = min(int(steps), 4)
            kwargs["guidance_scale"] = 0.0
        else:
            # FLUX.1-schnell：4 步，guidance_scale=0
            kwargs["num_inference_steps"] = 4
            kwargs["guidance_scale"] = 0.0
        image = pipe(**kwargs).images[0]
        return image, f"已用 {IMAGE_MODEL_ID} 生成关键帧（{width}×{height}）。"
    except Exception as e:
        return None, f"图像模型加载或推理失败：{type(e).__name__}: {e}"


# ===== 3. 漫剧片段（真实开源 LTX 文生视频）=====
def render_video(prompt, resolution, seconds, steps, seed):
    if not prompt.strip():
        return None, "请输入画面提示词。"
    try:
        from diffusers.utils import export_to_video

        pipe = _video_pipe()
        fps = 24
        num_frames = min(int(seconds) * fps, 81)  # 免费额度下限制帧数，先出短样片
        width, height = (768, 512) if resolution == "横屏 480p" else (512, 768)
        generator = torch.Generator(device=_DEVICE).manual_seed(int(seed))
        out = pipe(
            prompt=prompt,
            negative_prompt="blurry, low quality, distorted, watermark",
            width=width,
            height=height,
            num_frames=num_frames,
            num_inference_steps=int(steps),
            guidance_scale=3.0,
            generator=generator,
        )
        frames = out.frames[0]
        video_path = os.path.join(tempfile.gettempdir(), "ltx_clip.mp4")
        export_to_video(frames, video_path, fps=fps)
        return video_path, f"已用 {VIDEO_MODEL_ID} 生成 {num_frames} 帧短样片（{width}×{height}）。"
    except Exception as e:
        return None, f"视频模型加载或推理失败：{type(e).__name__}: {e}"


# ===== 4. AI 配音（漫剧旁白 / 角色对白）=====
def _parse_script(text):
    """把漫剧对白脚本切成 [(role, text), ...]。
    支持 [S1]、[S2]、[旁白] 标注；无标注按整段旁白处理。"""
    text = (text or "").strip()
    if not text:
        return []

    def _clean(role, s):
        s = s.strip()
        if role == "旁白":
            s = re.sub(r"^旁白[:：]\s*", "", s)
        return s.strip()

    parts = re.split(r"\[(S1|S2|旁白)\]", text)
    segments = []
    if len(parts) == 1:
        segments.append(("旁白", _clean("旁白", parts[0])))
    else:
        lead = parts[0].strip()
        if lead:
            segments.append(("旁白", _clean("旁白", lead)))
        for i in range(1, len(parts) - 1, 2):
            role = parts[i]
            seg = _clean(role, parts[i + 1])
            if seg:
                segments.append((role, seg))
    return [(r, t) for r, t in segments if t]


def _edge_segment(idx, text, voice, rate):
    import edge_tts

    seg_path = os.path.join(tempfile.gettempdir(), f"edge_seg_{idx}.mp3")
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    communicate.save_sync(seg_path)
    return seg_path


def _merge_mp3(paths, out_path):
    """合并多段 MP3；pydub/ffmpeg 不可用时回退返回首段。"""
    try:
        from pydub import AudioSegment

        combined = AudioSegment.empty()
        for p in paths:
            combined += AudioSegment.from_mp3(p)
        combined.export(out_path, format="mp3")
        return out_path, None
    except Exception as e:
        return paths[0], f"多段合并失败（缺 ffmpeg/pydub），仅保留首段：{type(e).__name__}"


def _api_speech(text, out_path):
    """OpenAI 兼容 /audio/speech；返回 (path, error)。"""
    import json
    import urllib.request

    if not (TTS_BASE_URL and TTS_API_KEY and TTS_MODEL):
        return None, "外部 TTS API 未配置完整（需 TTS_BASE_URL / TTS_API_KEY / TTS_MODEL）。"
    body = {
        "model": TTS_MODEL,
        "input": text,
        "voice": TTS_VOICE or "default",
        "response_format": "mp3",
    }
    req = urllib.request.Request(
        TTS_BASE_URL.rstrip("/") + "/audio/speech",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TTS_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    with open(out_path, "wb") as f:
        f.write(data)
    return out_path, None


def tts_speech(text, channel, voice, rate):
    if not text.strip():
        return None, "请输入要配音的文本。"
    try:
        segments = _parse_script(text)

        if channel == "外部 TTS API":
            out_path = os.path.join(tempfile.gettempdir(), "tts_api.mp3")
            plain = " ".join(t for _, t in segments)
            res, err = _api_speech(plain, out_path)
            if res:
                return res, f"外部 TTS API 模型 {TTS_MODEL}，已生成配音。"
            return None, err

        # edge-tts 通道：按角色分配音色
        paths = []
        for idx, (role, seg) in enumerate(segments):
            v = ROLE_VOICE.get(role, voice)
            paths.append(_edge_segment(idx, seg, v, rate))

        out_path = os.path.join(tempfile.gettempdir(), "tts_edge.mp3")
        if len(paths) == 1:
            import shutil

            shutil.copy(paths[0], out_path)
            warn = None
        else:
            out_path, warn = _merge_mp3(paths, out_path)

        roles = "/".join(sorted({r for r, _ in segments}))
        msg = f"edge-tts 生成 {len(segments)} 段（角色：{roles}），语速 {rate}。"
        if warn:
            msg += " " + warn
        return out_path, msg
    except Exception as e:
        return None, f"配音生成失败：{type(e).__name__}: {e}"


# ===== 5. 数字人口播（SadTalker 接入位，重模型）=====
def render_talker(source_image, audio, size, batch_size, use_enhancer, still_mode):
    """TODO 接入 SadTalker：
    1. 克隆仓库与权重到 Space（或从 HF Hub 拉取）；
    2. 调用 inference：--source_image 照片 --driven_audio 音频
       --size {size} --batch_size {batch_size} --preprocess crop --still {still_mode}；
       enhancer 仅在 use_enhancer 时传 gfpgan；
    3. 返回生成的 MP4。
    低显存默认：256 / batch 1 / 关增强；高清与增强需 8GB+ 显存。
    """
    if source_image is None or audio is None:
        return None, "请先上传正面照片和音频（WAV/MP3）。"
    return None, (
        "数字人推理占位已就绪。参数："
        f"分辨率 {size}，batch {batch_size}，增强 {'开' if use_enhancer else '关'}，"
        f"still {'开' if still_mode else '关'}。\n"
        "接入 SadTalker 权重后此处返回对口型 MP4；免费额度仅适合短样片。"
    )


with gr.Blocks(title="开源 AI 内容工作台") as demo:
    gr.Markdown(
        "## 开源 AI 内容工作台\n"
        "对话、关键帧、漫剧片段与配音已接入可运行链路；数字人为离线样片接入位。"
        "免费 ZeroGPU 仅适合短样片，不支持 7×24 直播。"
    )

    # --- Tab 1：对话助手 ---
    with gr.Tab("对话助手"):
        gr.Markdown(f"模型：`{CHAT_MODEL_ID}`（Apache-2.0，GPU 推理）")
        chat = gr.Chatbot(type="messages", height=360)
        chat_msg = gr.Textbox(placeholder="输入问题，例如：帮我分析这个跨境选品的卖点……")
        with gr.Row():
            system_prompt = gr.Textbox(
                value="你是跨境电商选品与内容助手，回答简洁、分点。",
                label="系统提示词", scale=2,
            )
            max_tokens = gr.Slider(128, 1024, value=512, step=64, label="最大回复长度")
            temperature = gr.Slider(0.1, 1.0, value=0.7, step=0.1, label="随机性")
        chat_msg.submit(
            chat_reply,
            [chat_msg, chat, system_prompt, max_tokens, temperature],
            [chat],
        )

    # --- Tab 2：漫剧关键帧 ---
    with gr.Tab("漫剧关键帧"):
        gr.Markdown(f"模型：`{IMAGE_MODEL_ID}`（文生图，漫剧分镜首帧）")
        img_prompt = gr.Textbox(label="画面提示词", lines=3, placeholder="例：夜晚都市天台，动漫风格，少女回头，镜头缓慢推进")
        img_neg = gr.Textbox(label="反向提示词（可选）", lines=1, placeholder="模糊、低质、畸变、多余手指")
        with gr.Row():
            img_width = gr.Dropdown([512, 768, 1024], value=768, label="宽")
            img_height = gr.Dropdown([512, 768, 1024], value=768, label="高")
            img_steps = gr.Slider(1, 8, value=4, step=1, label="采样步数")
            img_seed = gr.Number(value=42, label="Seed")
        img_btn = gr.Button("生成关键帧", variant="primary")
        img_out = gr.Image(label="生成结果")
        img_msg = gr.Textbox(label="状态", lines=2)
        img_btn.click(generate_image, [img_prompt, img_neg, img_width, img_height, img_steps, img_seed], [img_out, img_msg])

    # --- Tab 3：漫剧片段 ---
    with gr.Tab("漫剧片段"):
        gr.Markdown(f"模型：`{VIDEO_MODEL_ID}`（轻量开源文生视频，免费额度仅出短样片）")
        video_prompt = gr.Textbox(label="画面提示词", lines=3, placeholder="例：少女在天台转身，发丝飘动，城市夜景灯光闪烁")
        with gr.Row():
            video_res = gr.Dropdown(["竖屏 480p", "横屏 480p"], value="竖屏 480p", label="分辨率")
            video_sec = gr.Slider(2, 5, value=3, step=1, label="时长（秒，上限受额度限制）")
            video_steps = gr.Slider(4, 30, value=20, step=1, label="采样步数")
            video_seed = gr.Number(value=42, label="Seed")
        video_btn = gr.Button("生成片段", variant="primary")
        video_out = gr.Video(label="生成结果")
        video_msg = gr.Textbox(label="状态", lines=3)
        video_btn.click(
            render_video,
            [video_prompt, video_res, video_sec, video_steps, video_seed],
            [video_out, video_msg],
        )

    # --- Tab 4：AI 配音 ---
    with gr.Tab("AI 配音"):
        gr.Markdown(
            "漫剧配音：**edge-tts** 免费在线合成（CPU 可跑，支持 `[S1]`/`[S2]` 角色对白）；"
            "**外部 TTS API** 为 OpenAI 兼容通道，需在 Space 环境变量配置 "
            "`TTS_BASE_URL` / `TTS_API_KEY` / `TTS_MODEL`（可选 `TTS_VOICE`）。"
        )
        tts_channel = gr.Radio(
            ["edge-tts", "外部 TTS API"], value="edge-tts", label="配音通道"
        )
        tts_text = gr.Textbox(
            label="配音文本（旁白或对白脚本）",
            lines=4,
            placeholder="旁白：夜晚，少女站在天台望向城市灯火。\n[S1] 你终于来了。\n[S2] 我以为你不会等我。",
        )
        with gr.Row():
            tts_voice = gr.Dropdown(VOICE_CHOICES, value=VOICE_CHOICES[0], label="旁白/默认音色")
            tts_rate = gr.Dropdown(["-20%", "-10%", "+0%", "+10%", "+20%"], value="+0%", label="语速")
        tts_btn = gr.Button("生成配音", variant="primary")
        tts_out = gr.Audio(label="配音结果", type="filepath")
        tts_msg = gr.Textbox(label="状态", lines=2)
        tts_btn.click(tts_speech, [tts_text, tts_channel, tts_voice, tts_rate], [tts_out, tts_msg])

    # --- Tab 5：数字人口播 ---
    with gr.Tab("数字人口播"):
        with gr.Row():
            talker_img = gr.Image(label="正面照片（人脸清晰）", type="filepath")
            talker_audio = gr.Audio(label="语音音频（WAV/MP3）", type="filepath")
        with gr.Row():
            talker_size = gr.Dropdown(["256", "512"], value="256", label="人脸分辨率")
            talker_batch = gr.Slider(1, 2, value=1, step=1, label="Batch size")
            talker_enhancer = gr.Checkbox(value=False, label="人脸增强（更耗显存）")
            talker_still = gr.Checkbox(value=True, label="Still 模式（减少头部晃动）")
        talker_btn = gr.Button("生成口播样片", variant="primary")
        talker_video = gr.Video(label="生成结果")
        talker_msg = gr.Textbox(label="状态", lines=3)
        talker_btn.click(
            render_talker,
            [talker_img, talker_audio, talker_size, talker_batch, talker_enhancer, talker_still],
            [talker_video, talker_msg],
        )

    gr.Markdown(
        "### 显存与许可提醒\n"
        "- 对话 1.5B：BF16 权重约 3GB，量化后更低；ZeroGPU 可承载。\n"
        "- 图像 FLUX.1-schnell：约 12GB 显存；省显存可在代码顶部切到 SDXL-Turbo（6~8GB）。\n"
        "- 视频 LTX-Video：短片段、480p；长片段/720p 与 14B+ 模型免费额度跑不动。\n"
        "- 配音 edge-tts 为在线语音服务，非本地权重模型；商用前核对其使用条款。\n"
        "- 外部 TTS API 密钥只放 Space Secrets/环境变量，不进前端与公开仓库。\n"
        "- 本地音色克隆候选 XTTS-v2 为 CPML 非商用许可，仅作样片预留；商用前核对各模型 LICENSE。\n"
        "- 数字人/视频：免费额度仅够短样片；商用前核对各模型 LICENSE。"
    )

if __name__ == "__main__":
    demo.launch()
