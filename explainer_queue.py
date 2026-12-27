"""The queue of explainer videos: what goes out next, and a page that shows it.

queue/explainers/<NN-name>/ holds one video that has been reviewed and merged:
  video.json    title, description, hashtags and the spoken lines
  scenes.js     the 3D pictures
  preview.jpg   a sheet of stills, for the reviewer

These always go first. autopilot.py publishes the lowest-numbered one on each run and only
makes a video of its own when this folder is empty.

    python explainer_queue.py          rewrite QUEUE.md
    python explainer_queue.py count    how many are waiting
    python explainer_queue.py files    <folder> <file name of its finished video>, per line
    python explainer_queue.py do "queue: remove 02-name"    also: next, restore
    python explainer_queue.py site <dir>    build the web page, videos included
"""
import hashlib, json, os, re, shutil, subprocess, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
QUEUE_DIR = ROOT / "queue" / "explainers"
REMOVED_DIR = ROOT / "queue" / "removed"     # taken out by hand; can be put back
PAGE = ROOT / "QUEUE.md"
RELEASE = "queue-videos"     # finished videos waiting to go out, one file each
WORKFLOW = ROOT / ".github" / "workflows" / "autopilot.yml"
HOME = ZoneInfo("Europe/Bucharest")


def waiting(niche_id="codeaz", folder=None):
    """[(folder, video)] in publishing order. An unreadable item is left out here and
    listed on the page, so one bad file cannot stop the ones behind it."""
    out = []
    for path in sorted((folder or QUEUE_DIR).glob("*/video.json")):
        try:
            video = json.loads(path.read_text())
        except ValueError:
            continue
        if video.get("niche", "codeaz") == niche_id and (path.parent / "scenes.js").exists():
            out.append((path.parent, video))
    # "order" is set when somebody moves a video to the front; otherwise the number decides
    return sorted(out, key=lambda i: (i[1].get("order", 0), i[0].name))


def note_problem(item, problem):
    """Remember on the item itself why it could not be made; None clears it."""
    path = item / "video.json"
    video = json.loads(path.read_text())
    if video.get("problem") == problem:
        return
    video.pop("problem", None)
    if problem:
        video["problem"] = problem
    path.write_text(json.dumps(video, indent=2, ensure_ascii=False) + "\n")


def file_name(item):
    """The finished video's file name. It changes with anything that changes the picture or
    the words, so a file found under it is exactly the version that was reviewed."""
    video = json.loads((item / "video.json").read_text())
    for note in ("problem", "order"):     # where it stands in the queue is not what it shows
        video.pop(note, None)
    h = hashlib.sha1(json.dumps(video, sort_keys=True).encode())
    for path in (item / "scenes.js", ROOT / "explainer" / "stage.js", ROOT / "explainer" / "render.py"):
        h.update(path.read_bytes())
    return f"{item.name}-{h.hexdigest()[:10]}.mp4"


def file_url(item):
    repo = os.environ.get("GITHUB_REPOSITORY", "codeaz-org/mpt")
    return f"https://github.com/{repo}/releases/download/{RELEASE}/{file_name(item)}"


def is_ready(item):
    try:
        # not HEAD: the file host turns those away
        with urllib.request.urlopen(file_url(item), timeout=30) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False


def fetch(item, out):
    """The file the reviewer watched, or a fresh render when there is none."""
    try:
        tmp = Path(out).with_suffix(".part")
        urllib.request.urlretrieve(file_url(item), tmp)
        tmp.rename(out)
        return Path(out)
    except (urllib.error.URLError, OSError) as e:
        print(f"[queue] no finished file for {item.name} ({e}); rendering it", flush=True)
        return render(item, out)


def render(item, out):
    """Render in the explainer's own Python, whose packages stay apart from
    MoneyPrinterTurbo's. Set EXPLAINER_PYTHON to its interpreter."""
    python = os.environ.get("EXPLAINER_PYTHON") or sys.executable
    r = subprocess.run([python, str(ROOT / "explainer" / "render.py"), str(item), "--out", str(out)],
                       stderr=subprocess.PIPE, text=True, timeout=45 * 60)
    if r.returncode:
        tail = [l for l in (r.stderr or "").strip().splitlines() if l.strip()]
        print(r.stderr, file=sys.stderr, flush=True)
        raise RuntimeError(tail[-1][:200] if tail else f"render.py exited {r.returncode}")
    return Path(out)


def meta(video):
    return {"title": video["title"], "description": video["description"],
            "hashtags": video.get("hashtags") or []}


# ---------- changes asked for on the web page ----------
def _find(name, folder):
    if not re.fullmatch(r"\d+-[a-z0-9-]+", name) or not (folder / name / "video.json").exists():
        raise ValueError(f"there is no video called {name[:60]!r} there")
    return folder / name


def apply(command):
    """Carry out "queue: remove|next|restore <name>" and say what was done."""
    m = re.fullmatch(r"\s*queue:\s*(remove|next|restore)\s+(\S+)\s*", command)
    if not m:
        raise ValueError("expected: queue: remove, next or restore, then a video's name")
    verb, name = m.groups()
    item = _find(name, REMOVED_DIR if verb == "restore" else QUEUE_DIR)
    path = item / "video.json"
    video = json.loads(path.read_text())
    if verb == "next":
        video["order"] = min([v.get("order", 0) for _, v in waiting()] + [0]) - 1
        path.write_text(json.dumps(video, indent=2, ensure_ascii=False) + "\n")
        return f"**{video['title']}** goes out next."
    target = (REMOVED_DIR if verb == "remove" else QUEUE_DIR) / name
    if target.exists():
        raise ValueError(f"{name} is already there")
    video.pop("order", None)
    path.write_text(json.dumps(video, indent=2, ensure_ascii=False) + "\n")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(item), str(target))
    return (f"**{video['title']}** is out of the queue. It can be put back from the same page."
            if verb == "remove" else f"**{video['title']}** is back in the queue.")


# ---------- the page ----------
def slots(n, now=None, workflow=None):
    """The next n publishing times, read from the workflow's own schedule."""
    text = (workflow or WORKFLOW).read_text()
    times = sorted({(int(h), int(m)) for m, h in re.findall(r'cron:\s*"(\d+) (\d+) \* \* \*"', text)})
    now = now or datetime.now(timezone.utc)
    out, day = [], now.replace(hour=0, minute=0, second=0, microsecond=0)
    while times and len(out) < n:
        out += [t for t in (day + timedelta(hours=h, minutes=m) for h, m in times) if t > now]
        day += timedelta(days=1)
    return out[:n]


def _cell(s): return str(s).replace("|", "\\|").replace("\n", " ")


def page(uploads=(), now=None, folder=None, workflow=None, watchable=lambda item: False):
    items, repo = waiting(folder=folder), os.environ.get("GITHUB_REPOSITORY", "codeaz-org/mpt")
    ready = [i for i in items if not i[1].get("problem")]
    stuck = [i for i in items if i[1].get("problem")]
    lines = ["# Video queue", ""]
    if ready:
        n = len(ready)
        lines += [f"**{n} video{'s' * (n != 1)} waiting.** These go out first, one per run. "
                  "The autopilot makes its own videos only when this list is empty.", "",
                  "| # | Video | Goes out around (Romania) | |", "|---|---|---|---|"]
        for i, ((path, video), t) in enumerate(zip(ready, slots(n, now, workflow)), 1):
            when = t.astimezone(HOME)
            links = [f"[watch]({file_url(path)})"] if watchable(path) else []
            if (path / "preview.jpg").exists():
                links.append(f"[stills](queue/explainers/{path.name}/preview.jpg)")
            shown = " · ".join(links)
            lines.append(f"| {i} | [{_cell(video['title'])}](queue/explainers/{path.name}) | "
                         f"{when:%a} {when.day} {when:%b, %H:%M} | {shown} |")
    else:
        lines += ["**Nothing is waiting,** so the autopilot is making its own videos."]
    if stuck:
        lines += ["", "## Needs fixing", "", "Skipped until they render. Each run tries again.", ""]
        lines += [f"- [{_cell(v['title'])}](queue/explainers/{p.name}): {_cell(v['problem'])}" for p, v in stuck]
    recent = [u for u in uploads if u.get("niche") == "codeaz"][-10:][::-1]
    if recent:
        lines += ["", "## Published lately", "", "| When (UTC) | Video | Made by | Also on |", "|---|---|---|---|"]
        for u in recent:
            title = _cell(u.get("title") or u.get("topic") or "?")
            link = f"[{title}](https://youtu.be/{u['youtube']})" if u.get("youtube") else title
            also = ", ".join(n for k, n in (("tiktok", "TikTok"), ("instagram", "Instagram"), ("linkedin", "LinkedIn")) if u.get(k))
            lines.append(f"| {(u.get('ts') or '')[:16].replace('T', ' ')} | {link} | "
                         f"{'Queue' if u.get('mode') == 'explainer' else 'Autopilot'} | {also or 'YouTube only'} |")
    owner, name = repo.split("/")
    lines += ["", "---", "", f"**[Open the queue page](https://{owner}.github.io/{name}/)** to play, remove or reorder videos. "
              "Times are the scheduled ones; GitHub often starts late. "
              f"[Runs](https://github.com/{repo}/actions/workflows/autopilot.yml)", ""]
    return "\n".join(lines)


def site(out):
    """The web page with its data and the finished videos, ready to be hosted."""
    out = Path(out)
    (out / "v").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "queue" / "page.html", out / "index.html")
    shutil.copy(ROOT / "explainer" / "fonts" / "Sora.ttf", out / "Sora.ttf")
    def card(item, video):
        name = file_name(item)
        try:
            urllib.request.urlretrieve(file_url(item), out / "v" / name)
        except (urllib.error.URLError, OSError):
            name = None
        return {"name": item.name, "title": video["title"], "about": video["description"],
                "question": video.get("question"), "problem": video.get("problem"),
                "video": f"v/{name}" if name else None}
    removed = []
    for path in sorted(REMOVED_DIR.glob("*/video.json"), reverse=True)[:12]:
        removed.append({"name": path.parent.name, "title": json.loads(path.read_text())["title"]})
    state = ROOT / "posted.json"
    uploads = json.loads(state.read_text()).get("uploads", []) if state.exists() else []
    recent = [{"title": u.get("title") or u.get("topic"), "youtube": u.get("youtube"), "ts": u.get("ts"),
               "queued": u.get("mode") == "explainer",
               "on": [n for k, n in (("tiktok", "TikTok"), ("instagram", "Instagram"), ("linkedin", "LinkedIn")) if u.get(k)]}
              for u in uploads if u.get("niche") == "codeaz"][-8:][::-1]
    day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(seconds=1)
    data = {"repo": os.environ.get("GITHUB_REPOSITORY", "codeaz-org/mpt"),
            "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "slots": [f"{t:%H:%M}" for t in slots(3, day)],
            "waiting": [card(i, v) for i, v in waiting()], "removed": removed, "recent": recent}
    (out / "queue.json").write_text(json.dumps(data, ensure_ascii=False))


def write_page():
    state = ROOT / "posted.json"
    uploads = json.loads(state.read_text()).get("uploads", []) if state.exists() else []
    PAGE.write_text(page(uploads, watchable=is_ready))


if __name__ == "__main__":
    if sys.argv[1:] == ["count"]:
        print(len(waiting()))
    elif sys.argv[1:] == ["files"]:
        for item, _ in waiting():
            print(item.relative_to(ROOT), file_name(item))
    elif sys.argv[1:2] == ["do"] and len(sys.argv) == 3:
        try:
            print(apply(sys.argv[2]))
        except ValueError as e:
            sys.exit(f"Nothing changed: {e}.")
    elif sys.argv[1:2] == ["site"] and len(sys.argv) == 3:
        site(sys.argv[2])
    else:
        write_page()
