"""Generate per-scene cloned Urdu narration, then render a vertical Short."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import soundfile as sf
import torch
from omnivoice import OmniVoice
from viralurdu.renderer import render

MODEL = "mlwithabdullah/omnivoice-urdu-3h"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--script",default="content/ai_jobs_short.json")
    p.add_argument("--reference",default="data/shamir_voice_reference.wav")
    p.add_argument("--out",default="output/ai-jobs-with-shamir-voice.mp4")
    p.add_argument("--device",choices=["cpu","cuda:0"],default="cpu")
    p.add_argument("--speed",type=float,default=0.96)
    p.add_argument("--steps",type=int,default=16)
    a=p.parse_args()
    script_path=Path(a.script); ref=Path(a.reference); out=Path(a.out)
    if not script_path.is_file(): raise FileNotFoundError(script_path)
    if not ref.is_file(): raise FileNotFoundError(ref)
    script=json.loads(script_path.read_text(encoding="utf-8"))
    dtype=torch.float32 if a.device=="cpu" else torch.float16
    print("Loading voice model once...")
    model=OmniVoice.from_pretrained(MODEL,device_map=a.device,dtype=dtype,load_asr=True)
    audio_dir=out.parent/(out.stem+"_voice")
    audio_dir.mkdir(parents=True,exist_ok=True)
    audio_files=[]
    for i,scene in enumerate(script["scenes"]):
        text=scene["spoken"]
        target=audio_dir/f"scene_{i:02d}.wav"
        print(f"Generating scene {i+1}/{len(script['scenes'])}...")
        result=model.generate(text=text,ref_audio=str(ref),speed=a.speed,num_step=a.steps)
        waveform=result[0]
        if hasattr(waveform,"detach"): waveform=waveform.detach().cpu().numpy()
        sf.write(str(target),waveform,24000)
        audio_files.append(target)
    print("Rendering vertical video...")
    render(script,out,scene_audio_files=audio_files)
    print(f"VIDEO READY: {out.resolve()}")
    print(f"SUBTITLES: {out.with_suffix('.srt').resolve()}")

if __name__=="__main__": main()
