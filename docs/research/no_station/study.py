"""Fixed study design and open station metadata. Run scripts from the repo root."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "docs/research/places_location"))
from transfer import MODELS as OLD_MODELS, STATIONS as PILOT, Station, distance
from wxc import consensus, daily, eccc, openmeteo
from wxc.refresh import api_id

CACHE = ROOT / "data/cache/no_station"
TRANSFER = ROOT / "data/cache/transfer"
if not TRANSFER.is_dir():
    TRANSFER = ROOT / "data/cache/handoff/29/data/cache/transfer"
PILOT_CACHE = ROOT / "data/cache"
if not (PILOT_CACHE / "prev").is_dir():
    PILOT_CACHE = ROOT / "data/cache/handoff/pilot-validation/inputs/e3006fa5d5ac"
CONFIG = json.loads((ROOT / "config/sources.json").read_text())
MODELS = CONFIG["deterministic_pool"]
LEADS = range(1, 8)
START, TEST, END, PAD = "2026-04-01", "2026-07-01", "2026-08-24", "2026-08-25"
STATIONS = (*PILOT,
    Station("3053536", "Jasper Warden", "mountain valley", 52.926389, -118.029722, 1020, 6),
    Station("11790J1", "Yoho Park", "mountain valley", 51.442889, -116.344556, 1602, 6),
    Station("3050778", "Bow Valley", "mountain valley", 51.083333, -115.066667, 1297.5, 6),
    Station("502I001", "Carman U of M CS", "prairie", 49.498111, -98.02975, 268.2, 6),
    Station("5010490", "Brandon RCS", "prairie", 49.9, -99.95, 409.4, 6),
    Station("1077501", "Smithers Airport Auto", "mountain valley", 54.824167, -127.189444, 517.6, 6),
    Station("USW00024217", "Bellingham", "coastal lowland", 48.7992, -122.5406, 45.7, 8),
    Station("USW00024229", "Portland International", "coastal metro", 45.5958, -122.6092, 6.7, 8),
    Station("USW00094224", "Astoria", "coastal lowland", 46.1569, -123.8833, 3.4, 8),
    Station("USW00024131", "Boise Air Terminal", "high plains", 43.5669, -116.2406, 860.5, 7),
    Station("USW00024143", "Great Falls", "high plains", 47.4733, -111.3828, 1117.7, 7),
    Station("USW00024033", "Billings", "high plains", 45.8072, -108.5461, 1094.2, 7),
    Station("USW00024011", "Bismarck", "prairie", 46.7708, -100.7606, 534.9, 6))
AIR = {"E223615":"Whitesail", "E216670":"Riverlodge", "E320051":"Industrial Ave",
       "E223616":"Haul Road", "E286269":"Yacht Club", "E282711":"Haisla Village"}
