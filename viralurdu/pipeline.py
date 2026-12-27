import json
from datetime import datetime
from .config import C
from .trends import ranked
from .scriptwriter import create_script,save
from .renderer import render
from .comfyui_client import generate_scene_images
from .publishers import youtube,instagram,tiktok
def run(dry_run=False,topic_override=None):
    rows=ranked()
    chosen={"topic":topic_override,"url":"","score":100} if topic_override else (rows[0] if rows else None)
    if not chosen: raise RuntimeError("No trend topics. Check network or configure RSS_FEEDS.")
    script=create_script(chosen["topic"],chosen.get("url",""))
    stamp=datetime.now().strftime("%Y%m%d_%H%M%S"); base=C["out"]/f"{stamp}_{script['id']}"
    jp=base.with_suffix(".json"); mp=base.with_suffix(".mp4")
    save(script,jp)
    scene_images=None
    if C.get("comfy_enabled"):
        scene_images=generate_scene_images(script,C["out"]/(base.name+"_ai"))
    render(script,mp,scene_images)
    result={"topic":chosen,"script":str(jp),"video":str(mp),"dry_run":dry_run,"voice_style":C.get("voice_style", "male-mixed"),"publishing":{}}
    if not dry_run:
        if C["yt"]: result["publishing"]["youtube"]=youtube.publish(mp,script,C).__dict__
        if C["ig"]: result["publishing"]["instagram"]=instagram.publish(mp,script,C).__dict__
        if C["tt"]: result["publishing"]["tiktok"]=tiktok.publish(mp,script,C).__dict__
    base.with_suffix(".result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2), encoding="utf-8")
    return result
