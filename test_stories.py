import subprocess, tempfile, unittest
from pathlib import Path
import stories


def fake_say(text, voice, rate, path):
    secs = len(text.split()) * .33
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=220:d={secs}",
                    "-c:a", "libmp3lame", str(path)], check=True)
    return []


def fake_clip(term, used, path, need):
    n = len(used); used.add(n)
    hue = n * 47 % 360
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    f"testsrc2=s=720x1280:r=25:d={need + .5}", "-vf", f"hue=h={hue}:s=.5",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


class StoriesTest(unittest.TestCase):
    cfg = stories.load()

    def test_scripts_are_short_and_sourced(self):
        ids = [s["id"] for s in self.cfg["stories"]]
        self.assertEqual(len(ids), len(set(ids)))
        for s in self.cfg["stories"]:
            words = sum(len(b["say"].split()) for b in s["beats"])
            self.assertTrue(55 <= words <= 105, (s["id"], words))
            self.assertTrue(s["url"].startswith("https://") and s["source"])
            for b in s["beats"]:
                self.assertEqual(b["say"].count("*") % 2, 0, b["say"])
                self.assertTrue(b["shots"])

    def test_words_keep_the_voices_timing_and_stars(self):
        got = stories.timed_words("It *really worked*. Yes", [(0, 1), (1, 2), (2, 3), (3, 4)], 4)
        self.assertEqual([(w, s) for w, s, *_ in got],
                         [("It", False), ("really", True), ("worked.", True), ("Yes", False)])
        spread = stories.timed_words("one two three", [], 3)
        self.assertAlmostEqual(spread[-1][3], 3)

    def test_captions_never_run_across_a_sentence(self):
        words = stories.timed_words("It worked. Then more came", [], 3)
        self.assertEqual([" ".join(w[0] for w in g) for g in stories.groups(words)],
                         ["It worked.", "Then more came"])

    def test_a_story_renders_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            s = dict(self.cfg["stories"][1], beats=self.cfg["stories"][1]["beats"][:3])
            out = stories.render(s, self.cfg, Path(d), fake_clip, fake_say)
            words = sum(len(b["say"].split()) for b in s["beats"])
            want = words * .33 + 3 * stories.PAUSE + stories.END_CARD
            self.assertAlmostEqual(stories.duration(out), want, delta=.35)


if __name__ == "__main__":
    unittest.main()
