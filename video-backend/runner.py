#!/usr/bin/env python3
import json, sys, os, base64, io
from PIL import Image, ImageOps
from pathlib import Path
import torch
from diffusers import WanPipeline, LTXPipeline
from diffusers.utils import export_to_video

def main():
    data = json.load(sys.stdin)
    if any(data.get(k) for k in ("narration","background_music","subtitles")):
        raise ValueError("Audio and subtitles are not supported yet")
    if data.get("quality") != "720p":
        raise ValueError("Only 720p requested quality is supported by this runner")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")
    model = data.get("model", "Default")
    width, height = {"9:16":(720,1280),"16:9":(1280,720),"1:1":(720,720)}[data["aspect_ratio"]]
    image = None
    if data.get("image_base64"):
        if model == "LTX-Video":
            raise ValueError("Image-to-video requires Wan")
        from diffusers import WanImageToVideoPipeline
        raw = base64.b64decode(data["image_base64"], validate=True)
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError("Image too large")
        with Image.open(io.BytesIO(raw)) as source:
            if source.width * source.height > 16000000:
                raise ValueError("Image dimensions too large")
            image = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), (width, height))
        pipe = WanImageToVideoPipeline.from_pretrained(os.environ.get("WAN_I2V_MODEL_ID", "Wan-AI/Wan2.2-I2V-A14B-Diffusers"), torch_dtype=torch.bfloat16)
        frames, fps = 81, 16
    elif model == "LTX-Video":
        # LTX dimensions must be divisible by 32.
        width, height = width//32*32, height//32*32
        pipe = LTXPipeline.from_pretrained(os.environ.get("LTX_MODEL_ID","Lightricks/LTX-Video"), torch_dtype=torch.bfloat16)
        frames, fps = 97, 24
    else:
        pipe = WanPipeline.from_pretrained(os.environ.get("WAN_MODEL_ID","Wan-AI/Wan2.2-T2V-A14B-Diffusers"), torch_dtype=torch.bfloat16)
        frames, fps = 81, 16
    pipe.enable_model_cpu_offload()
    def report_progress(pipeline, step, timestep, callback_kwargs):
        target = Path(sys.argv[1] + ".progress")
        temporary = target.with_suffix(".tmp")
        temporary.write_text(str(min(95, int((step + 1) * 95 / 40))))
        temporary.replace(target)
        return callback_kwargs
    extra = {"image": image} if image is not None else {}
    result = pipe(**extra, prompt=data["prompt"], width=width, height=height, num_frames=frames, num_inference_steps=40, callback_on_step_end=report_progress)
    export_to_video(result.frames[0], sys.argv[1], fps=fps)

if __name__ == "__main__":
    main()
