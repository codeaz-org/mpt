"""Short true stories of things people built with AI, told over real stock footage.

Separate from autopilot.py on purpose: it renders to ./out and publishes nothing.
Every script is final text in stories.json, so there is no model in this path.

    PEXELS_API_KEY=... python stories.py            # every story
    PEXELS_API_KEY=... python stories.py bmw birds  # some

One line of narration is one beat; its `shots` cut evenly across it. Captions follow the
voice word by word. Each video carries a small 'stock footage' label and names its source.
"""
import asyncio, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
W, H, FPS = 1080, 1920, 30
PAUSE, END_CARD = 0.12, 2.4
SEARCH = "https://api.pexels.com/videos/search"
WORD = re.compile(r"[^\W_]+(?:['\u2019.][^\W_]+)*")


def log(msg): print(f"[stories] {msg}", flush=True)


def load(path=ROOT / "stories.json"):
    return json.loads(Path(path).read_text())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed: {r.stderr[-1500:]}")
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", str(path)]))


# ----------------------------------------------------------------- voice --
def spoken(say): return say.replace("*", "")


def speak(text, voice, rate, path):
    """Narrate one line. Returns [(start, end)] for each word, or [] without timings."""
    import edge_tts

    async def go():
        words = []
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(text, voice, rate=rate,
                                                boundary="WordBoundary").stream():
                if c["type"] == "audio":
                    f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        return words
    for attempt in range(6):
        try:
            return asyncio.run(go())
        except Exception as e:   # the free voice service drops connections under load
            if attempt == 5:
                raise
            log(f"  voice dropped ({type(e).__name__}), trying again")
            time.sleep(5 * (attempt + 1))


def timed_words(say, stamps, length):
    """[(word, starred, start, end)]. Uses the voice's own timings when they match the
    words on screen, else spreads the line by word length."""
    raw = say.split()
    out, on = [], False
    for w in raw:
        starts = w.startswith("*")
        on = on or starts
        out.append((w.replace("*", ""), on))
        if w.rstrip(".,?!").endswith("*"):
            on = False
    if len(stamps) == len(out):
        return [(w, s, a, b) for (w, s), (a, b) in zip(out, stamps)]
    total, t, timed = sum(len(w) + 1 for w, _ in out), 0.0, []
    for w, s in out:
        d = length * (len(w) + 1) / total
        timed.append((w, s, t, t + d))
        t += d
    return timed


# --------------------------------------------------------------- footage --
def best_file(video):
    files = [f for f in video.get("video_files", [])
             if f.get("width") and f.get("height") and f["height"] > f["width"] >= 720]
    return min(files, key=lambda f: abs(f["width"] - W), default=None)


def match(term, video):
    """How many of the search words the clip's own title contains. The search ranks loosely:
    'remote control hand' led with a drone, 'annoyed person phone' with a woman crying."""
    title = re.sub(r"[^a-z]+", " ", (video.get("url") or "").lower()).split()
    return sum(any(t.startswith(w[:5]) for t in title) for w in term.lower().split())


def fetch(term, used, path, need):
    """The unused portrait clip whose title fits the term best, among those long enough;
    shorter searches of the same term if the exact one finds nothing."""
    words = term.split()
    for q in dict.fromkeys([term, " ".join(words[:2]), words[0]]):
        r = requests.get(SEARCH, headers={"Authorization": os.environ["PEXELS_API_KEY"].strip()},
                         params={"query": q, "orientation": "portrait", "per_page": 40}, timeout=30)
        r.raise_for_status()
        for v in sorted(r.json().get("videos", []), key=lambda v: -match(term, v)):
            f = best_file(v)
            if not f or v["id"] in used or v.get("duration", 0) < need + .3:
                continue
            dl = requests.get(f["link"], timeout=180)
            if dl.ok and len(dl.content) > 50_000:
                path.write_bytes(dl.content)
                used.add(v["id"])
                log(f"  {term!r} -> {v.get('url')}")
                return path
    raise RuntimeError(f"no footage for {term!r}")


def cut(src, dst, frames):
    """One shot: filled to the frame, a touch darker so captions read, exact in frames."""
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-an", "-vf",
         f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,"
         "eq=contrast=1.08:saturation=1.1:brightness=-0.04,tpad=stop_mode=clone:stop_duration=3",
         "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
         "-pix_fmt", "yuv420p", str(dst)])


# -------------------------------------------------------------- captions --
def ts(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def groups(words, most=3, chars=17):
    """Two or three words at a time, never across a full stop."""
    out, cur = [], []
    for w in words:
        if cur and (len(cur) >= most or sum(len(x[0]) + 1 for x in cur) + len(w[0]) > chars
                    or cur[-1][0][-1] in ".?!"):
            out.append(cur)
            cur = []
        cur.append(w)
    return out + ([cur] if cur else [])


def captions(beats, total, source, font="Montserrat"):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Say,{font} ExtraBold,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,-1,0,1,7,3,5,90,90,0,1
Style: Small,{font},42,&H30FFFFFF,&H00FFFFFF,&H80000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,8,60,60,250,1
Style: Name,{font} ExtraBold,170,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,-3,0,1,0,0,5,60,60,0,1
Style: From,{font},40,&H20FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows, end = [], total - END_CARD
    line = lambda a, b, style, text: rows.append(
        f"Dialogue: 0,{ts(a)},{ts(b)},{style},,0,0,0,,{text}")
    for at, length, words in beats:
        gs = groups(words)
        for i, g in enumerate(gs):
            stop = gs[i + 1][0][2] if i + 1 < len(gs) else length
            text = " ".join((r"{\c&H1EB0F2&}" + w + r"{\c&HFFFFFF&}") if star else w
                            for w, star, _, _ in g)
            line(at + g[0][2], at + stop, "Say",
                 rf"{{\pos({W // 2},{int(H * .6)})\fscx86\fscy86\t(0,90,\fscx100\fscy100)}}" + text)
    line(0, end, "Small", "Stock footage. True story.")
    line(end, total, "Name", rf"{{\pos({W // 2},{int(H * .44)})}}CodeAZ")
    line(end, total, "From", rf"{{\pos({W // 2},{int(H * .53)})}}Story: {source}")
    return head + "\n".join(rows) + "\n"


# ---------------------------------------------------------------- render --
def render(story, cfg, out_dir=OUT, get_clip=fetch, say=speak):
    out_dir.mkdir(parents=True, exist_ok=True)
    used, shots, beats, audio, at_frame = set(), [], [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for i, b in enumerate(story["beats"]):
            voice = tmp / f"v{i}.mp3"
            stamps = say(spoken(b["say"]), cfg["voice"], cfg["rate"], voice)
            length = duration(voice)
            frames = round((length + PAUSE) * FPS)
            beats.append((at_frame / FPS, length, timed_words(b["say"], stamps, length)))
            audio.append((voice, at_frame / FPS))
            n = len(b["shots"])
            for j, term in enumerate(b["shots"]):
                k = frames * (j + 1) // n - frames * j // n
                raw = get_clip(term, used, tmp / f"r{i}-{j}.mp4", k / FPS)
                shot = tmp / f"s{i}-{j}.mp4"
                cut(raw, shot, k)
                shots.append(shot)
            at_frame += frames
        card = tmp / "card.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
             f"color=0x101418:s={W}x{H}:r={FPS}", "-frames:v", str(round(END_CARD * FPS)),
             "-vf", "setsar=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
             "-pix_fmt", "yuv420p", str(card)])
        total = at_frame / FPS + END_CARD
        (tmp / "list.txt").write_text("".join(f"file '{p}'\n" for p in shots + [card]))
        (tmp / "c.ass").write_text(captions(beats, total, story["source"]))
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i",
             str(tmp / "list.txt"), "-c", "copy", str(tmp / "cut.mp4")])
        # A quiet pulse of our own under the voice: no library track, no copyright claim.
        bed = ("aevalsrc='0.5*sin(2*PI*(46+70*exp(-30*mod(t,0.6)))*mod(t,0.6))*exp(-7*mod(t,0.6))"
               "+0.10*(sin(2*PI*110*t)+sin(2*PI*130.8*t)+sin(2*PI*164.8*t))*(0.6+0.4*sin(2*PI*t/4.8))"
               f"':d={total}:s=44100,volume=0.16,afade=t=in:d=0.4,afade=t=out:st={total - 1.6}:d=1.6[bed]")
        inputs, parts = [], []
        for n, (path, at) in enumerate(audio):
            inputs += ["-i", str(path)]
            parts.append(f"[{n + 1}:a]aresample=44100,adelay={round(at * 1000)}:all=1[a{n}]")
        mix = "".join(f"[a{n}]" for n in range(len(audio)))
        graph = ";".join(parts + [bed, f"{mix}[bed]amix=inputs={len(audio) + 1}:normalize=0,"
                                       "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                                  f"[0:v]ass={tmp / 'c.ass'}[v]"])
        dst = out_dir / f"{story['id']}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp / "cut.mp4"), *inputs,
             "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(dst)])
    script = " ".join(spoken(b["say"]) for b in story["beats"])
    dst.with_suffix(".txt").write_text(f"{story['title']}\n\n{script}\n\nSource: {story['source']}\n{story['url']}\n")
    log(f"{story['id']}: {duration(dst):.1f}s -> {dst}")
    return dst


def main(ids):
    cfg = load()
    if not (os.environ.get("PEXELS_API_KEY") or "").strip():
        sys.exit("PEXELS_API_KEY is not set")
    failed = []
    for s in cfg["stories"]:
        if ids and s["id"] not in ids:
            continue
        try:
            render(s, cfg)
        except Exception as e:   # one bad search must not cost the other videos
            failed.append(s["id"])
            log(f"{s['id']} FAILED: {type(e).__name__}: {str(e)[:400]}")
    if failed:
        sys.exit("failed: " + ", ".join(failed))


if __name__ == "__main__":
    main(sys.argv[1:])
