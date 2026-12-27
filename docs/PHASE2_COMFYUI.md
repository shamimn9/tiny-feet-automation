# Phase 2 — ComfyUI local image generation

## GPU identification
In Windows PowerShell run `nvidia-smi`, or from the project root:
`python -m viralurdu.cli hardware`
Record the GPU model and total VRAM. 32 GB system RAM helps model offloading but does not replace GPU VRAM.

## Model choice
- 4–6 GB VRAM: begin with SD 1.5 using `workflows/sd15_api.json`.
- 8 GB or more: test SDXL Base at reduced resolution/offloading using `workflows/sdxl_api.json`.
- SDXL Lightning can be faster, but needs a matching Lightning checkpoint/LoRA workflow; it is not a drop-in replacement for the base checkpoint.
- Wan 2.1 T2V 1.3B is a candidate for later short video generation, but wait for exact VRAM and use a tested ComfyUI workflow.

Model sources:
- SD 1.5: https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5
- SDXL: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0
- SDXL Lightning: https://huggingface.co/ByteDance/SDXL-Lightning
- Wan 2.1 T2V 1.3B: https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B

## Install and connect
1. Install ComfyUI using its official Windows NVIDIA guide: https://docs.comfy.org/installation
2. Start ComfyUI and confirm http://127.0.0.1:8188 opens.
3. Put the selected checkpoint in `ComfyUI/models/checkpoints/`.
4. Ensure the filename in the chosen workflow matches the downloaded checkpoint.
5. In this project's `.env`, set:
```
ENABLE_COMFYUI=true
COMFYUI_URL=http://127.0.0.1:8188
COMFYUI_WORKFLOW=workflows/sd15_api.json
```
Use `workflows/sdxl_api.json` for SDXL.
6. From the project root run:
```
pip install -r requirements.txt
python -m viralurdu.cli hardware
python -m viralurdu.cli run --dry-run --topic "مصنوعی ذہانت"
```

The Python pipeline submits one image-generation job per storyboard scene through ComfyUI's `/prompt`, polls `/history`, and downloads outputs through `/view`. It overlays Urdu captions and animates each still with FFmpeg zoom/pan. If ComfyUI fails, it falls back to native graphic cards.

## Important scope
This phase creates AI-generated still scenes and animates them. It does not yet invoke a text-to-video diffusion model for every scene. That is intentionally deferred until GPU VRAM is identified; it avoids promising that a large model will fit or finish in time.
