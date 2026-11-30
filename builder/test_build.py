import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402

class Built(unittest.TestCase):
    def test_the_two_backends(self):
        self.assertEqual([(c["repo"], c["card"]) for c in build.BUILT],
                         [("SixLauncher/VIctory-NVIDIA", "nvidia"), ("SixLauncher/VIctory-AMD", "amd")])
        self.assertTrue(all(build.REPO_RE.match(c["repo"]) for c in build.BUILT))

    def test_archive_name_is_plain(self):
        name = build.archive_name("victory", "SixLauncher/VIctory-NVIDIA", "41adb55167fa778fcaa5dc36fa18a1fa8dacd657")
        self.assertEqual(name, "victory-sixlauncher-victory-nvidia-41adb55167fa.tar.gz")
        self.assertTrue(all(c.isalnum() or c in "._-" for c in name))

    def test_manifests_put_nvidia_first_and_say_the_card(self):
        builds = [{"family": "victory", "file": "a.tar.gz", "repo": "SixLauncher/VIctory-AMD", "card": "amd"},
                  {"family": "victory", "file": "n.tar.gz", "repo": "SixLauncher/VIctory-NVIDIA", "card": "nvidia"}]
        v2, v1 = build.manifests(builds, [], "now")
        self.assertEqual([b["card"] for b in v2["builds"]], ["nvidia", "amd"])
        self.assertEqual((v2["recommended"], v2["victory"]["file"]), ("victory", "n.tar.gz"))
        self.assertNotIn("min_score", v2)
        self.assertEqual([b["card"] for b in v1["builds"]], ["nvidia", "amd"])

    def test_a_run_with_no_new_commit_publishes_nothing(self):
        b = [{"repo": "SixLauncher/VIctory-NVIDIA", "commit": "c1", "file": "n.tar.gz", "card": "nvidia"},
             {"repo": "SixLauncher/VIctory-AMD", "commit": "c2", "file": "a.tar.gz", "card": "amd"}]
        self.assertTrue(build.unchanged(b, {"builds": [dict(x, sha256="s") for x in b]}))
        moved = [dict(b[0], commit="c3", file="n2.tar.gz"), b[1]]
        self.assertFalse(build.unchanged(moved, {"builds": b}), "a new commit")
        self.assertFalse(build.unchanged(b, {"builds": b[:1]}), "a build added")
        self.assertFalse(build.unchanged([], {}), "nothing at all is published, not kept")


class Supplied(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.src = self.tmp.name
        build._supplied.clear()
        self.orig = build.http
        self.geteuid = build.os.geteuid
        build.os.geteuid = lambda: 1000  # no chown in tests

    def tearDown(self):
        build.http = self.orig
        build.os.geteuid = self.geteuid
        self.tmp.cleanup()

    def test_fills_a_missing_table_and_checks_it(self):
        item = build.SUPPLIED[0]
        os.makedirs(os.path.join(self.src, os.path.dirname(item["path"])))
        build.http = lambda *a, **k: b"not the table"
        with self.assertRaises(RuntimeError):
            build.supply_missing(self.src)
        self.assertFalse(os.path.exists(os.path.join(self.src, item["path"])))
        good = os.environ.get("BCPACK_TABLE")
        if not good:
            self.skipTest("set BCPACK_TABLE to the real file to check the SHA-256")
        build.http = lambda *a, **k: open(good, "rb").read()
        self.assertEqual(build.supply_missing(self.src), [item["path"]])
        self.assertEqual(build.supply_missing(self.src), [], "already there: left alone")

    def test_only_where_the_folder_exists(self):
        build.http = lambda *a, **k: self.fail("no download for a tree without the folder")
        self.assertEqual(build.supply_missing(self.src), [])


class Flagged(unittest.TestCase):
    def scan(self, **states):
        return {"verdict": "flagged", "files": [
            {"name": n, "sha256": n, "state": st, "malicious": 2 if st == "flagged" else 0, "engines": 69}
            for n, st in states.items()]}

    def test_an_extra_is_dropped(self):
        import tempfile
        with tempfile.TemporaryDirectory() as stage:
            for n in ("victory.exe", "victory-play.exe", "victory-play.pdb", "victory-warm.exe"):
                open(os.path.join(stage, n), "w").close()
            vt = build.drop_flagged_extras("victory", self.scan(**{
                "victory.exe": "clean", "victory-play.exe": "flagged", "victory-warm.exe": "clean"}), stage)
            self.assertEqual(vt["verdict"], "clean")
            self.assertEqual([f["name"] for f in vt["files"]], ["victory.exe", "victory-warm.exe"])
            self.assertEqual([d["name"] for d in vt["dropped"]], ["victory-play.exe"])
            self.assertEqual(sorted(os.listdir(stage)), ["victory-warm.exe", "victory.exe"])

    def test_the_main_program_keeps_the_build_out(self):
        self.assertIsNone(build.drop_flagged_extras("victory", self.scan(**{"victory.exe": "flagged", "a.exe": "clean"}), "/nonexistent"))
        self.assertIsNone(build.drop_flagged_extras("xcl", self.scan(**{"xcl.exe": "clean", "opus.dll": "flagged"}), "/nonexistent"))

    def test_still_pending_stays_pending(self):
        import tempfile
        with tempfile.TemporaryDirectory() as stage:
            vt = build.drop_flagged_extras("victory", self.scan(**{"victory.exe": "pending", "x.exe": "flagged"}), stage)
            self.assertEqual(vt["verdict"], "pending")


if __name__ == "__main__":
    unittest.main()
