# Writing an explainer video

One real question, one clear 3D animation, 40 to 60 seconds, 1080x1920.

**Pick the question from what people really ask** (Google and YouTube suggestions, Reddit), never an invented one. It must be answerable with things that move. Skip anything already in `posted.json` or `queue/explainers/`.

**Check the facts** against the original source, or two independent ones, and list the links in `sources`. Say "often" when it is often, not always. Label made-up figures "example" on screen.

## video.json

`title`, `description` (ends on a question to the viewer), `hashtags`, `question`, `sources`, `music` (`calm`, `curious`, `bright`) and `scenes`: 6 to 9 of `{"id", "say"}`, plus `{"id": "end", "dur": 2.8}`. A scene lasts as long as its line; `"tail": 1.5` adds quiet time after it.

Write for the ear: one idea a scene, short sentences, no jargon left unexplained. The first line is the question itself, in under 6 seconds. Stop on the last useful thing; no recap.

## scenes.js

`scene('id', (t, c, f, at, dur) => { ... })` draws the moment `t` seconds into the scene. It must depend on `t` alone. `at('some words')` gives the second those words are spoken: hang every move on it.

- `const V = W.view({ hy: .41, ...W.shot(keys, t) })` is the camera. x is right, y up, z toward the viewer; `dist` 9 to 10 shows about 6.5 units across.
- `W.hall(c, V)` is the default room. Then draw back to front: `W.podium`, `W.machine` (the AI), `W.slab` (words on a block), `W.box`, `W.solid` (any outline pushed into depth), `W.crumbs`.
- `W.label(text, V(x, y, z), show, size, kind)` puts a flat tag on a point: kinds `blue gold dark bad good bare`. `W.title([line, line])` is for the first scene, `W.endCard` for the last.
- `W.pop(t, a, b)`, `seg(t, a, b)` and `W.ease(name, k)` time things.

Keep everything between y 250 and 1380 px: captions sit at 1452 and the apps cover the rest. Something should change every two seconds. No logos or characters that belong to others. The queue's own videos are the best examples.

Render the stills, look at every one, fix what overlaps, then render the MP4 and check it.
