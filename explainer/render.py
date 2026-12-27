"""Render one explainer video: voice, 3D scenes, captions and music into a 1080x1920 MP4.

    python explainer/render.py queue/explainers/01-pick-17            # out/01-pick-17.mp4
    python explainer/render.py queue/explainers/01-pick-17 --preview  # preview.jpg only

An item is a folder with video.json (the words) and scenes.js (the pictures). The voice is
the channel's own edge-tts one from niches.json, free and without a key. Pictures are timed
from the recorded voice: scenes.js asks at('some words') for the second
those words are spoken, so changing a line re-times its scene by itself.
"""
import argparse, asyncio, base64, hashlib, json, os, re, subprocess, time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = Path(os.environ.get("EXPLAINER_CACHE") or Path.home() / ".cache" / "explainer")
SPEED, RATE, FPS = "+8%", 24000, 30     # the pace the channel's other videos use
LEAD, TAIL = 0.25, 0.45     # silence before and after the words of a scene
CHROME_ARGS = ["--no-sandbox", "--disable-dev-shm-usage"]


def log(msg): print(f"[explainer] {msg}", flush=True)


def load(item):
    item = Path(item)
    video = json.loads((item / "video.json").read_text())
    for key in ("title", "description", "scenes"):
        if not video.get(key):
            raise ValueError(f"{item.name}/video.json has no {key}")
    ids = [s["id"] for s in video["scenes"]]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{item.name}: two scenes share an id")
    if not (item / "scenes.js").exists():
        raise ValueError(f"{item.name} has no scenes.js")
    return video


# ---------- voice ----------
class NoVoice(RuntimeError):
    """The speech service did not answer. Stills can live with that; a video cannot."""


def niche_voice(video):
    """The same voice as the channel's other videos: niches.json has the one setting."""
    niches = json.loads((ROOT / "niches.json").read_text())["niches"]
    name = next(n["voice"] for n in niches if n["id"] == video.get("niche", "codeaz"))
    return re.sub(r"-(Male|Female)$", "", name)


# The service is free and some days drops half of all requests, so ask again quickly and often
# before giving up. Never another voice: the channel has one.
WAITS = (2, 2, 3, 3, 5, 5, 8, 10, 15, 20, 30)


def speak(text, voice, patient=True):
    """(samples at RATE, [[seconds, spoken text], ...]) from edge-tts, cached by content."""
    key = hashlib.sha1(f"{voice}|{SPEED}|{text}".encode()).hexdigest()
    path = CACHE / f"{key}.npz"
    if path.exists():
        with np.load(path) as z:
            return z["audio"], json.loads(str(z["marks"]))
    import edge_tts
    async def go():
        mp3, marks = b"", []
        async for part in edge_tts.Communicate(text, voice, rate=SPEED, boundary="WordBoundary").stream():
            if part["type"] == "audio":
                mp3 += part["data"]
            elif part["type"] == "WordBoundary":
                marks.append([part["offset"] / 1e7, part["text"]])
        return mp3, marks
    waits = WAITS if patient else ()
    for i in range(len(waits) + 1):
        try:
            mp3, marks = asyncio.run(go())
            if len(mp3) > 1000:
                break
            raise RuntimeError("no audio came back")
        except Exception as e:
            if i == len(waits):
                raise NoVoice(f"edge-tts: {type(e).__name__}: {str(e)[:120]}") from e
            log(f"voice did not answer ({type(e).__name__}), trying again in {waits[i]}s")
            time.sleep(waits[i])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"],
                         input=mp3, stdout=subprocess.PIPE, check=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    loud = np.flatnonzero(np.abs(audio) > 0.01)     # the service ends every line on a long silence
    audio = audio[: loud[-1] + 1200] if len(loud) else audio
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, audio=audio, marks=json.dumps(marks))
    return audio, marks


def _plain(s): return re.sub(r"[^\w]", "", s.lower())


def speak_lines(lines, voice, patient=True):
    try:
        return _speak_together(lines, voice, patient)
    except NoVoice:
        if not patient:
            raise
        # short requests get through more often, and each one that does is kept
        log("reading line by line instead")
        return [speak(line, voice, patient) for line in lines]


def _speak_together(lines, voice, patient):
    """[(samples, marks), ...], one per line, read in a single request: it sounds like one
    person telling one story, and the service gets one call instead of eight."""
    audio, marks = speak(" ".join(lines), voice, patient)
    letters, starts = "", []
    for at, said in marks:
        letters += _plain(said)
        starts += [at] * len(_plain(said))
    if letters != "".join(map(_plain, lines)):
        log("the voice's word marks do not match the text; reading line by line")
        return [speak(line, voice, patient) for line in lines]
    cuts, i = [], 0
    for line in lines:
        cuts.append(starts[i]); i += len(_plain(line))
    cuts.append(len(audio) / RATE + 1)
    out = []
    for a, b in zip(cuts, cuts[1:]):
        a, b = max(0, a - .05), b - .05
        part = audio[int(a * RATE): int(b * RATE)]
        loud = np.flatnonzero(np.abs(part) > 0.01)
        part = part[: loud[-1] + 1200].copy() if len(loud) else part.copy()
        k = min(len(part), 240)
        part[:k] *= np.linspace(0, 1, k); part[len(part) - k:] *= np.linspace(1, 0, k)
        out.append((part, [[at - a, said] for at, said in marks if a <= at < b]))
    return out


def word_times(text, seconds, marks, lead=LEAD):
    """[[word, start], ...] for one line. The service says when each word it spoke began;
    its words are matched to ours letter by letter, since it splits some differently."""
    words, letters, starts = text.split(), "", []
    for at, said in marks:
        letters += _plain(said)
        starts += [at] * len(_plain(said))
    if letters == _plain(text) and letters:
        out, i = [], 0
        for w in words:
            out.append([w, round(lead + starts[min(i, len(starts) - 1)], 3)])
            i += len(_plain(w))
        return out
    # no usable marks: share the time by the length of the words
    weight = lambda w: len(_plain(w)) + 1.4 + len(re.findall(r"\d", w)) * 3.2 + {",": 2.2, ";": 2.2, ":": 2.2, ".": 5, "?": 5, "!": 5}.get(w[-1], 0)
    total, t, out = sum(map(weight, words)), 0.0, []
    for w in words:
        out.append([w, round(lead + t, 3)])
        t += seconds * weight(w) / total
    return out


def captions(words, end, most=4, chars=22):
    """Group words into short lines, breaking where the sentence breathes."""
    lines, cur = [], []
    for w in words:
        if cur and (len(cur) >= most or len(" ".join(x[0] for x in cur + [w])) > chars):
            lines.append(cur); cur = []
        cur.append(w)
        if w[0][-1] in ".?!,;:":
            lines.append(cur); cur = []
    if cur:
        lines.append(cur)
    return [{"from": l[0][1] - 0.05, "to": (lines[i + 1][0][1] - 0.05 if i + 1 < len(lines) else end),
             "words": l} for i, l in enumerate(lines)]


def plan(video, stills=False):
    """Voice every scene, then lay the scenes end to end. Returns (times, voice track)."""
    times, parts, start = {}, [], 0.0
    lines = [s["say"].strip() for s in video["scenes"] if (s.get("say") or "").strip()]
    try:
        spoken_lines = iter(speak_lines(lines, niche_voice(video), patient=not stills))
    except NoVoice as e:
        if not stills:
            raise
        log(f"{e}; stills use guessed timing")
        spoken_lines = iter([(np.zeros(int(RATE * (len(l.split()) / 2.7 + .3)), np.float32), []) for l in lines])
    for s in video["scenes"]:
        say = (s.get("say") or "").strip()
        audio, marks = next(spoken_lines) if say else (np.zeros(0, np.float32), [])
        spoken = len(audio) / RATE
        dur = max(float(s.get("dur", 0)), LEAD + spoken + float(s.get("tail", TAIL)) if say else 0)
        dur = round(dur * FPS) / FPS
        words = word_times(say, spoken, marks) if say else []
        times[s["id"]] = {"start": round(start, 4), "dur": dur, "captions": captions(words, LEAD + spoken + 0.2),
                          "words": [[re.sub(r"[^\w']", "", w.lower()), t] for w, t in words]}
        track = np.zeros(int(round(dur * RATE)), np.float32)
        a = int(LEAD * RATE)
        track[a:a + len(audio)] = audio[:len(track) - a]
        parts.append(track); start += dur
    return times, np.concatenate(parts)


# ---------- music ----------
CHORDS = {"calm": [[49, 61, 65, 68], [47, 59, 63, 66], [42, 58, 61, 66], [49, 61, 65, 68]],
          "curious": [[47, 59, 62, 66], [50, 57, 62, 66], [45, 57, 61, 64], [52, 56, 59, 64]],
          "bright": [[48, 60, 64, 67], [45, 60, 64, 69], [41, 60, 65, 69], [43, 59, 62, 67]]}


def music(seconds, mood="calm", bpm=96):
    """A quiet bed made from scratch: soft chords, a low root and a light beat."""
    n, bar, rng = int(seconds * RATE), 240 / bpm, np.random.default_rng(4)
    out, chords = np.zeros(n + RATE * 4), CHORDS.get(mood, CHORDS["calm"])
    def add(at, wave):
        a = int(at * RATE); b = min(len(out), a + len(wave)); out[a:b] += wave[:b - a]
    f = lambda m: 440 * 2 ** ((m - 69) / 12)
    b = 0
    while b * bar < seconds:
        ch, t = chords[b % len(chords)], np.arange(int(bar * 1.25 * RATE)) / RATE
        env = np.minimum(1, t / .5) * np.clip((bar * 1.25 - t) / (bar * .35), 0, 1)
        add(b * bar, sum(np.sin(TAU * f(m) * d * t) + .25 * np.sin(TAU * f(m) * 2 * d * t) for m in ch[1:] for d in (.997, 1.003)) * env * .03)
        for s in (0, 1.5):
            u = np.arange(int(bar * RATE)) / RATE
            add(b * bar + s * 60 / bpm, sum(np.sin(TAU * f(m) * u) * np.exp(-u * 3) + .3 * np.sin(TAU * f(m) * 2 * u) * np.exp(-u * 6) for m in ch[1:]) * .035)
        v = np.arange(int(.9 * RATE)) / RATE
        for s in (0, 2.5): add(b * bar + s * 60 / bpm, np.sin(TAU * f(ch[0] - 12) * v) * np.exp(-v * 2.2) * np.minimum(1, v / .01) * .12)
        if b:
            k = np.arange(int(.22 * RATE)) / RATE
            for s in (0, 2): add(b * bar + s * 60 / bpm, np.sin(TAU * (48 * k + 9 * (1 - np.exp(-k * 30)))) * np.exp(-k * 16) * .2)
            h = rng.standard_normal(int(.05 * RATE)); h = np.diff(h, prepend=0) * np.exp(-np.arange(len(h)) / RATE * 90)
            for s in np.arange(.5, 4, 1): add(b * bar + s * 60 / bpm, h * .018)
        b += 1
    out = out[:n]
    out *= np.minimum(1, np.arange(n) / (RATE * .3)) * np.clip((n - np.arange(n)) / (RATE * 1.2), 0, 1)
    return (out / (np.abs(out).max() + 1e-9)).astype(np.float32)


TAU = 2 * np.pi


def write_wav(path, x):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def soundtrack(voice, video, path):
    voice = voice / (np.abs(voice).max() + 1e-9) * .85
    # the bed sits under the voice and lifts a little where nobody speaks
    box = int(RATE * .35)
    talk = np.convolve(np.abs(voice), np.ones(box) / box, "same")
    level = .085 + .085 * np.clip(1 - talk / .02, 0, 1)
    write_wav(path, voice + music(len(voice) / RATE, video.get("music", "calm")) * level)


# ---------- pictures ----------
class Stage:
    def __init__(self, item, times):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        exe = os.environ.get("CHROME_PATH")
        self._browser = self._pw.chromium.launch(args=CHROME_ARGS, **({"executable_path": exe} if exe else {}))
        self.page = self._browser.new_page(viewport={"width": 1080, "height": 1920})
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto((HERE / "stage.html").as_uri())
        self.page.evaluate("Promise.all([500,700,800].map(w => document.fonts.load(w + ' 50px Sora')))")
        self.page.evaluate("t => { TIMES = t }", times)
        self.page.add_script_tag(content=(Path(item) / "scenes.js").read_text())
        missing = [i for i in times if not self.page.evaluate("i => !!SCENES[i]", i)]
        if missing or self.errors:
            raise RuntimeError(f"scenes.js: {self.errors or 'no drawing for ' + ', '.join(missing)}")

    def frames(self, shots, quality=.92):
        """JPEG bytes for each (scene, second)."""
        for i in range(0, len(shots), 12):
            for data in self.page.evaluate("""([shots, q]) => shots.map(([id, t]) => { frame(id, t);
                    return document.querySelector('canvas').toDataURL('image/jpeg', q).slice(23) })""", [shots[i:i + 12], quality]):
                yield base64.b64decode(data)

    def close(self):
        self._browser.close(); self._pw.stop()


def ffmpeg(args, **kw):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, **kw)


def preview(item, times=None, out=None, count=12):
    """One picture of the whole video, for the pull request."""
    item = Path(item)
    times = times or plan(load(item), stills=True)[0]
    total = sum(t["dur"] for t in times.values())
    shots = []
    for id, t in times.items():
        k = max(1, round(count * t["dur"] / total))
        shots += [[id, t["dur"] * (i + .72) / k if k > 1 else t["dur"] * .8] for i in range(k)]
    cols = 6
    stage = Stage(item, times)
    try:
        pics = b"".join(stage.frames(shots, .9))
    finally:
        stage.close()
    out = Path(out or item / "preview.jpg")
    ffmpeg(["-f", "image2pipe", "-c:v", "mjpeg", "-i", "-", "-vf", f"scale=300:-1,tile={cols}x{-(-len(shots) // cols)}:padding=6:margin=6",
            "-frames:v", "1", "-q:v", "4", "-update", "1", str(out)], input=pics)
    return out


def render(item, out=None):
    item = Path(item)
    video = load(item)
    times, voice = plan(video)
    out = Path(out or ROOT / "out" / f"{item.name}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    wav, tmp = out.with_suffix(".wav"), out.with_name(out.stem + ".part.mp4")
    soundtrack(voice, video, wav)
    shots = [[id, round(i / FPS, 4)] for id, t in times.items() for i in range(round(t["dur"] * FPS))]
    log(f"{item.name}: {len(shots) / FPS:.1f}s, {len(shots)} frames")
    stage = Stage(item, times)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-",
                            "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                            "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", "48000", "-c:a", "aac", "-b:a", "160k",
                            "-movflags", "+faststart", "-shortest", str(tmp)], stdin=subprocess.PIPE)
    try:
        for i, jpg in enumerate(stage.frames(shots)):
            enc.stdin.write(jpg)
            if i % 300 == 299: log(f"  {i + 1}/{len(shots)}")
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError("ffmpeg could not write the video")
    finally:
        if enc.poll() is None: enc.kill()
        stage.close()
        wav.unlink(missing_ok=True)
    tmp.rename(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("item"); ap.add_argument("--preview", action="store_true"); ap.add_argument("--out")
    a = ap.parse_args()
    print(preview(a.item, out=a.out) if a.preview else render(a.item, a.out))
