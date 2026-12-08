#!/usr/bin/env python3
import json, sys, os
import torch
from diffusers import WanPipeline, LTXPipeline
from diffusers.utils import export_to_video

def main():
    data = json.load(sys.stdin)
    if data.get("image_base64") or any(data.get(k) for k in ("narration","background_music","subtitles")):
        raise ValueError("This runner supports text-to-video only")
    if data.get("quality") != "720p":
        raise ValueError("Only 720p requested quality is supported by this runner")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")
    model = data.get("model", "Default")
    width, height = {"9:16":(720,1280),"16:9":(1280,720),"1:1":(720,720)}[data["aspect_ratio"]]
    if model == "LTX-Video":
        # LTX dimensions must be divisible by 32.
        width, height = width//32*32, height//32*32
        pipe = LTXPipeline.from_pretrained(os.environ.get("LTX_MODEL_ID","Lightricks/LTX-Video"), torch_dtype=torch.bfloat16)
        frames, fps = 97, 24
    else:
        pipe = WanPipeline.from_pretrained(os.environ.get("WAN_MODEL_ID","Wan-AI/Wan2.2-T2V-A14B-Diffusers"), torch_dtype=torch.bfloat16)
        frames, fps = 81, 16
    pipe.enable_model_cpu_offload()
    result = pipe(prompt=data["prompt"], width=width, height=height, num_frames=frames, num_inference_steps=40)
    export_to_video(result.frames[0], sys.argv[1], fps=fps)

if __name__ == "__main__":
    main()
