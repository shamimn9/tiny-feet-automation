"""Phase 4 hybrid explainer renderer: 2D vector illustrations + infographic layouts."""
import math
import subprocess
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .config import C
from .audio import speak_segment

W, H = 1080, 1920
BG_TOP = (8, 17, 39)
BG_BOTTOM = (17, 39, 68)
PANEL = (19, 38, 68)
PANEL_2 = (27, 53, 87)
CYAN = (73, 220, 224)
YELLOW = (255, 202, 92)
PINK = (255, 112, 160)
PURPLE = (157, 132, 255)
WHITE = (247, 250, 255)
MUTED = (174, 196, 221)
GREEN = (111, 224, 169)


def font(size, bold=False):
    candidates = [C.get("font", "")]
    if bold:
        candidates += ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/tahomabd.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    candidates += ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/tahoma.ttf",
                   "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                pass
    return ImageFont.load_default()


def fit_lines(text, max_chars=24):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        candidate = (line + " " + word).strip()
        if len(candidate) > max_chars and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines or [""]


def rounded(draw, box, radius=28, fill=PANEL_2, outline=None, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def gradient_background():
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        t = y / max(1, H - 1)
        c = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3))
        for x in range(W):
            px[x, y] = c
    return im


def draw_robot(draw, cx, cy, scale=1.0):
    s = scale
    # Friendly mascot: head, antenna, eyes, body and articulated arms.
    draw.line((cx, cy-155*s, cx, cy-205*s), fill=CYAN, width=max(5, int(12*s)))
    draw.ellipse((cx-15*s, cy-222*s, cx+15*s, cy-192*s), fill=YELLOW)
    rounded(draw, (cx-145*s, cy-155*s, cx+145*s, cy+95*s), int(48*s), (42, 91, 128), CYAN, max(3, int(8*s)))
    draw.ellipse((cx-82*s, cy-78*s, cx-38*s, cy-34*s), fill=WHITE)
    draw.ellipse((cx+38*s, cy-78*s, cx+82*s, cy-34*s), fill=WHITE)
    draw.arc((cx-62*s, cy-20*s, cx+62*s, cy+65*s), 10, 170, fill=YELLOW, width=max(4, int(9*s)))
    rounded(draw, (cx-110*s, cy+118*s, cx+110*s, cy+270*s), int(35*s), PURPLE, WHITE, max(3, int(6*s)))
    draw.line((cx-110*s, cy+155*s, cx-205*s, cy+225*s), fill=CYAN, width=max(8, int(22*s)))
    draw.line((cx+110*s, cy+155*s, cx+205*s, cy+225*s), fill=CYAN, width=max(8, int(22*s)))
    draw.ellipse((cx-225*s, cy+205*s, cx-185*s, cy+245*s), fill=YELLOW)
    draw.ellipse((cx+185*s, cy+205*s, cx+225*s, cy+245*s), fill=YELLOW)
    for dx in (-70, 0, 70):
        draw.ellipse((cx+(dx-13)*s, cy+165*s, cx+(dx+13)*s, cy+191*s), fill=WHITE)


def draw_brain_network(draw, cx, cy):
    nodes = [(cx-125,cy-40),(cx-65,cy-125),(cx+35,cy-120),(cx+130,cy-35),
             (cx+90,cy+75),(cx-35,cy+125),(cx-145,cy+80),(cx,cy)]
    edges = [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,0),(0,7),(1,7),(2,7),(3,7),(4,7),(5,7),(6,7)]
    for a,b in edges:
        draw.line((*nodes[a], *nodes[b]), fill=(83, 169, 205), width=9)
    for i,(x,y) in enumerate(nodes):
        r = 28 if i != 7 else 42
        draw.ellipse((x-r,y-r,x+r,y+r), fill=YELLOW if i == 7 else CYAN, outline=WHITE, width=5)


def draw_phone(draw, cx, cy):
    rounded(draw, (cx-115,cy-205,cx+115,cy+205), 42, (27,42,73), CYAN, 10)
    rounded(draw, (cx-82,cy-145,cx+82,cy+130), 20, (46,82,117), None)
    draw.ellipse((cx-14,cy+154,cx+14,cy+182), fill=WHITE)
    for j, col in enumerate((PINK,YELLOW,GREEN)):
        rounded(draw,(cx-55+j*55,cy-95,cx-18+j*55,cy-58),12,col,None)
    draw.line((cx-48,cy+5,cx+45,cy+5), fill=WHITE, width=10)
    draw.line((cx-48,cy+42,cx+20,cy+42), fill=CYAN, width=10)


def draw_chart(draw, cx, cy):
    draw.line((cx-220,cy+150,cx+220,cy+150), fill=MUTED, width=8)
    heights = [105,185,255,330]
    colors = [CYAN,YELLOW,PINK,GREEN]
    for j,(h,col) in enumerate(zip(heights,colors)):
        x = cx-180+j*112
        rounded(draw,(x,cy+145-h,x+72,cy+145),18,col,None)
    draw.line((cx-190,cy+15,cx-70,cy-55,cx+45,cy-5,cx+175,cy-145), fill=WHITE, width=12)
    draw.polygon([(cx+175,cy-145),(cx+135,cy-135),(cx+166,cy-105)], fill=WHITE)


def draw_globe(draw, cx, cy):
    draw.ellipse((cx-175,cy-175,cx+175,cy+175), outline=CYAN, width=13)
    draw.arc((cx-90,cy-175,cx+90,cy+175), 0, 360, fill=YELLOW, width=10)
    draw.arc((cx-175,cy-85,cx+175,cy+85), 0, 360, fill=PINK, width=10)
    draw.line((cx-165,cy,cx+165,cy), fill=WHITE, width=7)


def draw_magnifier(draw, cx, cy):
    draw.ellipse((cx-150,cy-170,cx+115,cy+95), outline=CYAN, width=22)
    draw.line((cx+85,cy+75,cx+220,cy+215), fill=YELLOW, width=34)
    draw.ellipse((cx-75,cy-95,cx+40,cy+20), fill=(37,83,115), outline=WHITE, width=5)
    draw.line((cx-55,cy-20,cx-15,cy-62), fill=PINK, width=10)
    draw.line((cx-15,cy-62,cx+20,cy-25), fill=PINK, width=10)


def draw_flow(draw, cx, cy):
    cols = [CYAN,YELLOW,PINK]
    labels = ["INPUT","PROCESS","OUTPUT"]
    f = font(27, True)
    for j, col in enumerate(cols):
        x = cx-245+j*175
        rounded(draw,(x,cy-70,x+145,cy+85),28,col,None)
        draw.text((x+72,cy+8),labels[j],font=f,fill=(10,25,45),anchor="mm")
        if j < 2:
            draw.line((x+148,cy+5,x+170,cy+5), fill=WHITE, width=9)
            draw.polygon([(x+170,cy+5),(x+153,cy-10),(x+153,cy+20)], fill=WHITE)


def illustration(draw, scene, index):
    hint = (str(scene.get("visual", "")) + " " + str(scene.get("text", ""))).lower()
    cx, cy = 540, 690
    if any(k in hint for k in ("ai", "artificial", "zehanat", "intelligence", "robot")):
        draw_robot(draw, cx, cy, 0.9)
        draw_brain_network(draw, cx+245, cy-35)
    elif any(k in hint for k in ("chart", "data", "number", "growth", "trend")):
        draw_chart(draw, cx, cy)
    elif any(k in hint for k in ("phone", "mobile", "app", "social")):
        draw_phone(draw, cx, cy)
    elif any(k in hint for k in ("fact", "check", "source", "verify", "research")):
        draw_magnifier(draw, cx, cy)
    elif any(k in hint for k in ("process", "flow", "step", "how")):
        draw_flow(draw, cx, cy)
    elif any(k in hint for k in ("world", "global", "internet", "globe")):
        draw_globe(draw, cx, cy)
    else:
        # Alternate a small visual vocabulary instead of repeating one generic symbol.
        [draw_brain_network, draw_chart, draw_globe, draw_phone, draw_magnifier][index % 5](draw, cx, cy)


def card(scene, i, n, path, background=None):
    if background and Path(background).is_file():
        src = Image.open(background).convert("RGB").resize((W,H), Image.Resampling.LANCZOS)
        im = Image.blend(src, gradient_background(), 0.66)
    else:
        im = gradient_background()
    d = ImageDraw.Draw(im)
    # Soft decorative orbits and the main content frame.
    d.ellipse((805,125,1195,515), outline=(38,83,119), width=8)
    d.ellipse((-170,1330,260,1760), outline=(79,56,112), width=8)
    rounded(d,(48,72,1032,1848),58,PANEL,(49,83,121),5)
    rounded(d,(100,130,980,151),10,(43,67,98),None)
    rounded(d,(100,130,100+int(880*(i+1)/max(n,1)),151),10,CYAN,None)
    rounded(d,(110,205,970,315),38,(29,61,91),CYAN,3)
    d.text((540,260),"VIRAL URDU  /  EXPLAINED",font=font(34,True),fill=WHITE,anchor="mm")
    # Scene type and step marker.
    rounded(d,(115,365,385,425),24,(52,55,104),None)
    d.text((250,395),f"SCENE {i+1:02d}",font=font(26,True),fill=YELLOW,anchor="mm")
    illustration(d, scene, i)
    # Key concept chips: decorative metadata that makes the visual feel like an explainer.
    chips = ["SAMJHEIN", "EXAMPLE", "KEY IDEA"]
    for j,label in enumerate(chips):
        x = 145+j*265
        rounded(d,(x,960,x+225,1020),22,(32,63,94),None)
        d.text((x+112,990),label,font=font(23,True),fill=[CYAN,YELLOW,PINK][j],anchor="mm")
    text = scene.get("text", "")
    lines = fit_lines(text, 24)
    size = 68 if len(lines) <= 2 else 58 if len(lines) <= 3 else 49
    f = font(size, True)
    line_height = int(size*1.42)
    y = 1220 - (len(lines)-1)*line_height/2
    for line in lines:
        d.text((540,y),line,font=f,fill=WHITE,anchor="mm",stroke_width=1,stroke_fill=(5,12,28))
        y += line_height
    # Scene-synchronised Roman Urdu subtitle panel. The subtitle stays visible for
    # exactly the duration of its corresponding narration scene.
    subtitle = str(scene.get("subtitle", "")).strip()
    if subtitle:
        sub_lines = fit_lines(subtitle, 34)[:3]
        panel_top = 1325
        panel_bottom = panel_top + 58 + len(sub_lines) * 43
        rounded(d, (105, panel_top, 975, panel_bottom), 24, (8, 22, 43), CYAN, 3)
        sf = font(31 if len(sub_lines) <= 2 else 27, True)
        sy = panel_top + 34
        for sub_line in sub_lines:
            d.text((540, sy), sub_line, font=sf, fill=WHITE, anchor="mm")
            sy += 43
    # The CTA only appears on the final scene; other scenes get a restrained chapter footer.
    if i == n-1:
        rounded(d,(175,1510,905,1645),34,(37,68,103),YELLOW,3)
        d.text((540,1577),"Aap ki kya raye hai? Comment karein!",font=font(34,True),fill=YELLOW,anchor="mm")
    else:
        d.text((540,1580),"Seekhein • Samjhein • Share karein",font=font(30,True),fill=MUTED,anchor="mm")
    # Small brand mark and safe-area breathing room.
    d.text((540,1740),"ViralUrdu AI  |  Roman Urdu Explainers",font=font(25),fill=(137,164,196),anchor="mm")
    im.save(path, quality=95)


def render(script, out, scene_images=None, scene_audio_files=None):
    """Render hybrid scenes with per-scene narration and synchronised subtitles."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required.")
    work = out.parent / (out.stem + "_assets")
    work.mkdir(exist_ok=True)
    scenes = script["scenes"]
    narration = script.get("narration", [])
    if not scenes:
        raise ValueError("The script contains no scenes.")

    scene_audio = []
    scene_durations = []
    for i, scene in enumerate(scenes):
        voice_text = scene.get("subtitle") or (narration[i] if i < len(narration) else "")
        raw_voice = work / f"voice_{i:02}.wav"
        if scene_audio_files and i < len(scene_audio_files):
            raw_voice = Path(scene_audio_files[i])
            if not raw_voice.is_file():
                raise FileNotFoundError(f"Cloned voice segment not found: {raw_voice}")
            probe = subprocess.run([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(raw_voice)
            ], check=True, capture_output=True, text=True)
            voice_duration = float(probe.stdout.strip())
        else:
            voice_duration = speak_segment(voice_text, raw_voice) if voice_text else 0.0
        # When voice is available, hold the matching visual slightly after speech.
        # Otherwise retain a predictable silent-preview duration.
        fallback_each = max(3.0, C["duration"] / len(scenes))
        target_duration = max(3.0, voice_duration + 0.55) if voice_duration else fallback_each
        scene_durations.append(target_duration)
        padded_audio = work / f"audio_{i:02}.wav"
        if voice_duration:
            subprocess.run([
                "ffmpeg", "-y", "-i", str(raw_voice), "-af", "apad",
                "-t", f"{target_duration:.3f}", "-ar", "44100", "-ac", "2", str(padded_audio)
            ], check=True, capture_output=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-t", f"{target_duration:.3f}", "-ar", "44100", "-ac", "2", str(padded_audio)
            ], check=True, capture_output=True)
        scene_audio.append(padded_audio)

    # Export an editable SRT alongside the burned-in scene subtitle panels.
    def srt_time(seconds):
        millis = int(round(seconds * 1000))
        hours, millis = divmod(millis, 3_600_000)
        minutes, millis = divmod(millis, 60_000)
        secs, millis = divmod(millis, 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    cursor = 0.0
    srt_lines = []
    for i, scene in enumerate(scenes, 1):
        start_time = cursor
        cursor += scene_durations[i - 1]
        subtitle = str(scene.get("subtitle", "")).strip()
        if subtitle:
            srt_lines.extend([str(i), f"{srt_time(start_time)} --> {srt_time(cursor)}", subtitle, ""])
    out.with_suffix(".srt").write_text("\n".join(srt_lines), encoding="utf-8")

    clips = []
    for i, scene in enumerate(scenes):
        p = work / f"scene_{i:02}.png"
        bg = scene_images[i] if scene_images and i < len(scene_images) else None
        card(scene, i, len(scenes), p, bg)
        clip = work / f"clip_{i:02}.mp4"
        clips.append(clip)
        direction = "iw/2-(iw/zoom/2)" if i % 2 == 0 else "iw/2-(iw/zoom/2)+8*sin(on/18)"
        vf = f"zoompan=z='min(zoom+0.0007,1.08)':x='{direction}':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,format=yuv420p"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-t", f"{scene_durations[i]:.3f}",
            "-i", str(p), "-vf", vf, "-t", f"{scene_durations[i]:.3f}", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(clip)
        ], check=True, capture_output=True)

    def write_concat(items, path):
        path.write_text("".join(f"file '{item.resolve().as_posix()}'\n" for item in items), encoding="utf-8")

    video_list = work / "video_clips.txt"
    audio_list = work / "audio_clips.txt"
    write_concat(clips, video_list)
    write_concat(scene_audio, audio_list)
    joined_video = work / "joined_video.mp4"
    joined_audio = work / "joined_audio.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(video_list),
                    "-c", "copy", str(joined_video)], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(audio_list),
                    "-c:a", "pcm_s16le", str(joined_audio)], check=True, capture_output=True)
    subprocess.run([
        "ffmpeg", "-y", "-i", str(joined_video), "-i", str(joined_audio),
        "-map", "0:v:0", "-map", "1:a:0", "-r", "30", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", str(out)
    ], check=True, capture_output=True)
    return out
