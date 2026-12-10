import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


class TrailTests(unittest.TestCase):
    def test_detect_and_crop(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "walk.gpx")
            output = Path(directory, "walking.gpx")
            points = "".join(f'<trkpt lat="0" lon="{lon}"><time>2025-01-01T10:0{i}:00Z</time></trkpt>'
                             for i, lon in enumerate((0, .0005, .01, .02)))
            original = f'<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{points}</trkseg><trkseg>{points}</trkseg></trk></gpx>'
            source.write_text(original)
            cmd = [sys.executable, str(Path(__file__).with_name("trail.py")), str(source)]
            report = json.loads(subprocess.check_output(cmd))
            self.assertEqual(report["fast_intervals"][0]["start_time"], "2025-01-01T10:01:00Z")
            self.assertEqual(report["fast_intervals"][0]["end_time"], "2025-01-01T10:03:00Z")
            self.assertEqual([(r["segment"], r["start"], r["end"], r["seconds"]) for r in report["fast_intervals"]],
                             [(1, 2, 4, 120), (2, 2, 4, 120)])
            crop = cmd + ["--keep-through", "1:2", "--output", str(output)]
            subprocess.run(crop, check=True)
            self.assertEqual(len(ET.parse(output).findall(".//{*}trkpt")), 2)
            self.assertEqual(source.read_text(), original)
            self.assertEqual(subprocess.run(crop, capture_output=True).returncode, 2)
