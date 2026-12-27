import subprocess, shutil
def report():
    if not shutil.which("nvidia-smi"):
        return {"nvidia_smi":False,"message":"nvidia-smi not found. Check NVIDIA driver installation."}
    try:
        p=subprocess.run(["nvidia-smi","--query-gpu=name,memory.total,driver_version","--format=csv,noheader"],
                         text=True,capture_output=True,check=True)
        return {"nvidia_smi":True,"gpus":[dict(zip(["name","vram","driver"],[x.strip() for x in line.split(",")])) for line in p.stdout.strip().splitlines()]}
    except Exception as e: return {"nvidia_smi":True,"error":str(e)}
