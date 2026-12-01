import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from gainbo.disclosure import build, check, merge, shares  # noqa: E402
from gainbo.youtube_export import number, parse_date, read  # noqa: E402

FIX = os.path.join(HERE, "fixtures")


def fx(*names):
    return [os.path.join(FIX, n) for n in names]


class ReadTests(unittest.TestCase):
    def test_zip_export(self):
        e = read(fx("content-export.zip"))
        self.assertEqual(len(e.videos), 15)
        self.assertEqual(e.total_views, sum(v.views for v in e.videos))
        self.assertTrue(e.daily_is_channel_total)  # Totals.csv wins over Chart data.csv
        self.assertEqual(len(e.daily_views), 90)
        self.assertEqual(e.last_day, date(2026, 11, 28))

    def test_geography_and_age(self):
        e = read(fx("geography.csv", "age.csv"))
        self.assertEqual(e.countries[0], ("US", 9000.0))
        self.assertIn(("65+", 2.3), e.ages)
        self.assertEqual(e.ages[0][0], "18-24")

    def test_countries_not_listed_count_as_other(self):
        e = read([os.path.join(ROOT, "examples", "geography.csv")])
        self.assertEqual(e.countries[-1][0], "Other")
        d = shares(e.countries, from_views=True)
        self.assertEqual(d[0], {"label": "US", "pct": 40})  # 40.99%, rounded down
        self.assertEqual(d[-1]["label"], "Other")
        self.assertLessEqual(sum(x["pct"] for x in d), 100)

    def test_chinese_headers(self):
        e = read(fx("content-zh.csv"))
        self.assertEqual([v.title for v in e.videos], ["中文视频一", "中文视频二"])
        self.assertEqual(e.videos[1].published, date(2026, 10, 2))
        self.assertEqual(e.total_views, 5000)

    def test_numbers_and_dates(self):
        self.assertEqual(number("12,345"), 12345)
        self.assertEqual(number("4,8%"), 4.8)
        self.assertIsNone(number(""))
        self.assertEqual(parse_date("Nov 5, 2026"), date(2026, 11, 5))
        self.assertEqual(parse_date("5 Nov 2026"), date(2026, 11, 5))
        self.assertEqual(parse_date("2026年11月5日"), date(2026, 11, 5))
        self.assertIsNone(parse_date("soon"))
        self.assertEqual(parse_date("3 de nov. de 2026"), date(2026, 11, 3))
        self.assertEqual(parse_date("3. Okt. 2026"), date(2026, 10, 3))
        self.assertEqual(number("1.234", whole=True), 1234)
        self.assertEqual(number("1.234.567"), 1234567)
        self.assertEqual(number("1.234,5"), 1234.5)
        self.assertEqual(number("4.2"), 4.2)

    def test_odd_headers_and_other_languages(self):
        # A soft hyphen inside a header, as some Studio exports have had, and a Portuguese export.
        with tempfile.TemporaryDirectory() as t:
            en = os.path.join(t, "Table data.csv")
            with open(en, "w", encoding="utf-8-sig") as f:
                f.write("Content,Video title,Video pub\u00adlish time,Views\nTotal,,,1500\nabcdefghijk,One,\"Nov 3, 2026\",1500\n")
            e = read([en])
            self.assertEqual(e.videos[0].published, date(2026, 11, 3))
            pt = os.path.join(t, "Dados da tabela.csv")
            with open(pt, "w", encoding="utf-8") as f:
                f.write("Conteúdo,Título do vídeo,Horário de publicação do vídeo,Visualizações\nTotal,,,12.345\nabcdefghijk,Um,3 de nov. de 2026,12.345\n")
            e = read([pt])
            self.assertEqual(e.videos[0].views, 12345)
            self.assertEqual(e.videos[0].published, date(2026, 11, 3))


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.e = read(fx("content-export.zip", "geography.csv", "age.csv"))

    def build(self, **kw):
        args = dict(niche="Test", channel_url="https://www.youtube.com/@t", followers=10)
        args.update(kw)
        return build(self.e, **args)

    def test_only_last_90_days_and_passes_checks(self):
        d = self.build(sponsored_ids={"vid00000001"})
        self.assertEqual(len(d["uploads90d"]), 14)  # the 200-day-old video is left out
        self.assertTrue(any(u["sponsored"] for u in d["uploads90d"]))
        self.assertEqual(check(d), [])

    def test_shares_never_exceed_100(self):
        d = self.build()
        self.assertLessEqual(sum(x["pct"] for x in d["audienceCountries"]), 100)
        self.assertLessEqual(len(d["audienceCountries"]), 12)
        self.assertEqual(d["audienceCountries"][-1]["label"], "Other")
        self.assertEqual(shares([("a", 1), ("b", 1), ("c", 1)], from_views=True), [{"label": "a", "pct": 33}, {"label": "b", "pct": 33}, {"label": "c", "pct": 33}])

    def test_skip_items(self):
        d = self.build(share={"channels", "uploads90d"})
        self.assertNotIn("audienceAges", d)
        self.assertNotIn("sections", d)

    def test_check_finds_problems(self):
        d = self.build(channel_url="http://youtube.com/@t", niche="")
        fields = {i["field"] for i in check(d)}
        self.assertIn("niche", fields)
        self.assertIn("channels[0].url", fields)

    def test_merge_keeps_the_rest_of_the_page(self):
        current = {
            "template": "two_tier",
            "niche": "Hiking",
            "channels": [
                {"platform": "youtube", "url": "https://www.youtube.com/@t", "followers": 5},
                {"platform": "instagram", "url": "https://instagram.com/t", "followers": 900},
            ],
            "uploads90d": [{"title": "Reel", "url": "https://instagram.com/p/x", "publishedAt": "2026-11-01", "views": 3, "sponsored": False}],
            "sponsors": [{"brand": "Acme", "date": "2026-10-01"}],
            "sections": [{"kind": "notes", "blocks": [{"type": "text", "body": "hi"}]}],
        }
        m = merge(current, self.build())
        self.assertEqual(m["niche"], "Hiking")
        self.assertEqual(m["template"], "two_tier")
        self.assertEqual([c["platform"] for c in m["channels"]], ["youtube", "instagram"])
        self.assertEqual(m["channels"][0]["followers"], 10)
        self.assertEqual(len(m["uploads90d"]), 15)
        self.assertEqual(m["sponsors"], current["sponsors"])
        self.assertEqual([s["kind"] for s in m["sections"]], ["content_performance", "notes"])
        again = merge(m, self.build())
        self.assertEqual(len(again["sections"]), 2)
        self.assertEqual(check(m), [])


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "gainbo", *args], cwd=ROOT, capture_output=True, text=True)

    def test_demo(self):
        r = self.run_cli("demo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("虚构", r.stdout)
        self.assertIn("A day on the trail, no talking", r.stdout)
        r = self.run_cli("--lang", "en", "demo")
        self.assertIn("Most watched videos", r.stdout)

    def test_examples_are_up_to_date(self):
        with tempfile.TemporaryDirectory() as t:
            import shutil
            shutil.copy(os.path.join(ROOT, "examples", "make_examples.py"), t)
            subprocess.run([sys.executable, os.path.join(t, "make_examples.py")], check=True)
            for name in ("geography.csv", "age.csv"):
                with open(os.path.join(t, name), "rb") as a, open(os.path.join(ROOT, "examples", name), "rb") as b:
                    self.assertEqual(a.read(), b.read(), name)
            import zipfile
            with zipfile.ZipFile(os.path.join(t, "youtube-studio-export.zip")) as a, zipfile.ZipFile(os.path.join(ROOT, "examples", "youtube-studio-export.zip")) as b:
                self.assertEqual(a.namelist(), b.namelist())
                for name in a.namelist():
                    self.assertEqual(a.read(name), b.read(name), name)

    def test_summary_and_build(self):
        r = self.run_cli("summary", *fx("content-export.zip", "geography.csv", "age.csv"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("播放最多的视频", r.stdout)
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "page.json")
            r = self.run_cli("--lang", "en", "build", *fx("content-export.zip"), "--niche", "Test", "--channel-url", "https://www.youtube.com/@t", "--followers", "10", "--skip", "dailyViews", "--out", out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Check before publishing", r.stdout)
            with open(out, encoding="utf-8") as f:
                self.assertNotIn("sections", json.load(f))
            r = self.run_cli("consent", out, "--out", os.path.join(t, "consent.json"))
            self.assertEqual(r.returncode, 0)
            self.assertIn('"uploads90d"', r.stdout)


if __name__ == "__main__":
    unittest.main()
