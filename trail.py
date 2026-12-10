"""Find sustained fast intervals and trim a single-track GPX copy."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET


def sample(point):
    try:
        lat, lon = (float(point.attrib[k]) for k in ("lat", "lon"))
        stamp = datetime.fromisoformat(point.findtext("{*}time", "").replace("Z", "+00:00"))
        if -90 <= lat <= 90 and -180 <= lon <= 180 and stamp.tzinfo:
            return math.radians(lat), math.radians(lon), stamp
    except (ValueError, KeyError):
        pass


def inspect(segments, speed, duration):
    findings = []
    skipped = 0
    for seg, segment in enumerate(segments, 1):
        previous = start = None
        elapsed = distance = 0
        points = segment.findall("{*}trkpt")
        for i, point in enumerate(points, 1):
            current = sample(point)
            seconds = (current[2] - previous[2]).total_seconds() if previous and current else 0
            fast = False
            if seconds > 0:
                lat, lon, _ = previous
                a = math.sin((current[0]-lat)/2)**2 + math.cos(lat)*math.cos(current[0])*math.sin((current[1]-lon)/2)**2
                km = 12742 * math.asin(math.sqrt(min(1, max(0, a))))
                fast = km * 3600 / seconds >= speed
            elif i > 1:
                skipped += 1
            if fast:
                if start is None:
                    start = i - 1
                elapsed += seconds
                distance += km
            if start is not None and (not fast or i == len(points)):
                if elapsed >= duration:
                    end = i if fast else i - 1
                    findings.append(dict(segment=seg, start=start, end=end,
                                         start_time=points[start-1].findtext("{*}time"),
                                         end_time=points[end-1].findtext("{*}time"),
                                         seconds=elapsed, km=round(distance, 3)))
                start = None
                elapsed = distance = 0
            previous = current
    return {"fast_intervals": findings, "unusable_intervals": skipped}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gpx", type=Path)
    parser.add_argument("--kmh", type=float, default=18)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--keep-through", metavar="SEGMENT:POINT")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if not all(math.isfinite(v) and v > 0 for v in (args.kmh, args.seconds)):
            raise ValueError("Thresholds must be positive finite numbers.")
        tree = ET.parse(args.gpx)
        tracks = tree.findall("{*}trk")
        if len(tracks) != 1:
            raise ValueError("Expected one track in the GPX.")
        segments = tracks[0].findall("{*}trkseg")
        if bool(args.keep_through) != bool(args.output):
            raise ValueError("Use --keep-through and --output together.")
        if not args.output:
            print(json.dumps(inspect(segments, args.kmh, args.seconds), indent=2))
            return
        seg, index = map(int, args.keep_through.split(":"))
        if not 1 <= seg <= len(segments):
            raise ValueError("Segment out of range.")
        points = segments[seg-1].findall("{*}trkpt")
        if not 1 <= index <= len(points):
            raise ValueError("Point out of range.")
        for point in points[index:]:
            segments[seg-1].remove(point)
        for segment in segments[seg:]:
            tracks[0].remove(segment)
        with args.output.open("xb") as target:
            tree.write(target, encoding="utf-8", xml_declaration=True)
    except (OSError, ET.ParseError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
