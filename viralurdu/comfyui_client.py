import json, time, uuid
from pathlib import Path
import requests
from .config import C

class ComfyUIError(RuntimeError): pass

def generate_image(prompt, output_path, workflow_path=None):
    base=C["comfy_url"].rstrip("/")
    wf=Path(workflow_path or C["comfy_workflow"])
    if not wf.is_absolute(): wf=Path.cwd()/wf
    if not wf.exists(): raise ComfyUIError(f"Workflow not found: {wf}")
    graph=json.loads(wf.read_text(encoding="utf-8"))
    positive=False
    for node in graph.values():
        if node.get("class_type")=="CLIPTextEncode":
            text=node.get("inputs",{}).get("text","")
            if "__PROMPT__" in text:
                node["inputs"]["text"]=prompt
                positive=True
            elif "__NEGATIVE__" in text:
                node["inputs"]["text"]="text, watermark, logo, blurry, distorted anatomy"
    if not positive: raise ComfyUIError("Workflow requires a CLIPTextEncode prompt placeholder.")
    try:
        response=requests.post(base+"/prompt",json={"prompt":graph,"client_id":str(uuid.uuid4())},timeout=30)
        response.raise_for_status()
        pid=response.json()["prompt_id"]
        deadline=time.time()+C["comfy_timeout"]
        while time.time()<deadline:
            h=requests.get(f"{base}/history/{pid}",timeout=20); h.raise_for_status()
            outputs=h.json().get(pid,{}).get("outputs",{})
            for node_output in outputs.values():
                for img in node_output.get("images",[]):
                    params={"filename":img["filename"],"subfolder":img.get("subfolder",""),"type":img.get("type","output")}
                    data=requests.get(base+"/view",params=params,timeout=60); data.raise_for_status()
                    out=Path(output_path); out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(data.content)
                    return out
            time.sleep(2)
        raise ComfyUIError("ComfyUI generation timed out.")
    except requests.RequestException as exc:
        raise ComfyUIError(f"ComfyUI request failed: {exc}") from exc

def generate_scene_images(script, output_dir):
    output_dir=Path(output_dir); output_dir.mkdir(parents=True,exist_ok=True)
    results=[]
    for i,scene in enumerate(script["scenes"]):
        prompt=(f"Vertical cinematic editorial illustration, {scene.get('visual','digital art')}, "
                f"topic: {script['topic']}. Detailed composition, rich lighting, portrait format, "
                "no text, no watermark, no logos.")
        try: results.append(generate_image(prompt,output_dir/f"ai_scene_{i:02}.png"))
        except Exception as exc:
            print(f"[ComfyUI] Scene {i+1} fallback: {exc}")
            results.append(None)
    return results
