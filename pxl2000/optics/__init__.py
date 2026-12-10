"""Public optics catalog API plus physical lens/prism components."""
from __future__ import annotations

import json
import math
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[2] / "profiles" / "camera_heritage_catalog.json"


def load_catalog(path=None):
    data = json.loads((Path(path) if path else CATALOG).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("cameras"), list):
        raise ValueError("unsupported camera catalog")
    ids = [camera.get("id") for camera in data["cameras"]]
    if any(not item for item in ids) or len(ids) != len(set(ids)):
        raise ValueError("camera IDs must be unique")
    return data


def list_cameras(*, medium=None, use=None, year=None, catalog=None):
    data = catalog or load_catalog()
    result = []
    for camera in data["cameras"]:
        if medium and camera["medium"].lower() != medium.lower():
            continue
        if use and use.lower() not in [item.lower() for item in camera.get("use", [])]:
            continue
        if year is not None and not camera["era_start"] <= year <= camera["era_end"]:
            continue
        result.append(camera)
    return result


def get_camera(camera_id, catalog=None):
    for camera in (catalog or load_catalog())["cameras"]:
        if camera["id"] == camera_id:
            return camera
    raise KeyError(f"unknown camera: {camera_id}")


def period_profile(year, catalog=None):
    if not 1890 <= year <= 2100:
        raise ValueError("year must be between 1890 and 2100")
    data = catalog or load_catalog()
    periods = [period for period in data["periods"] if period["start"] <= year <= period["end"]]
    ids = list(dict.fromkeys(camera_id for period in periods for camera_id in period["camera_ids"]))
    return {
        "year": year,
        "periods": periods,
        "cameras": [get_camera(camera_id, data) for camera_id in ids],
        "warning": "Curated shortlist, not exhaustive; verify exact model release and local availability.",
    }


def field_of_view(focal_length_mm, sensor_width_mm, sensor_height_mm):
    if min(focal_length_mm, sensor_width_mm, sensor_height_mm) <= 0:
        raise ValueError("dimensions and focal length must be positive")
    return {
        axis: math.degrees(2 * math.atan(size / (2 * focal_length_mm)))
        for axis, size in (
            ("horizontal_degrees", sensor_width_mm),
            ("vertical_degrees", sensor_height_mm),
            ("diagonal_degrees", math.hypot(sensor_width_mm, sensor_height_mm)),
        )
    }


def camera_fov(camera_id, focal_length_mm, catalog=None):
    data = catalog or load_catalog()
    camera = get_camera(camera_id, data)
    width, height = camera.get("sensor_width_mm"), camera.get("sensor_height_mm")
    if width is None or height is None:
        sensor = data["sensor_formats"].get(camera["sensor_format"])
        if not sensor:
            raise ValueError(f"sensor dimensions unknown for {camera_id}")
        width, height = sensor["width_mm"], sensor["height_mm"]
    return field_of_view(focal_length_mm, width, height)


def nd_exposure_factor(stops):
    if not math.isfinite(stops) or stops < 0:
        raise ValueError("ND stops must be finite and non-negative")
    return 2.0 ** stops


def compatible_mounts(camera_id, lens_mount, catalog=None):
    return lens_mount in get_camera(camera_id, catalog).get("mounts", [])


def build_rig(camera_id, lens_mount, *, accessories=None, filters=None, catalog=None):
    data = catalog or load_catalog()
    camera = get_camera(camera_id, data)
    lenses = [
        lens for lens in data["lens_profiles"]
        if lens_mount in lens.get("mounts", [])
    ]
    if not lenses or not compatible_mounts(camera_id, lens_mount, data):
        raise ValueError(f"mount {lens_mount!r} is not catalog-compatible with {camera_id}")
    accessory_map = {item["id"]: item for item in data["accessories"]}
    filter_map = {item["id"]: item for item in data["filters"]}
    accessories = accessories or []
    filters = filters or []
    unknown_accessories = sorted(set(accessories) - accessory_map.keys())
    unknown_filters = sorted(set(filters) - filter_map.keys())
    if unknown_accessories or unknown_filters:
        raise ValueError(
            f"unknown rig components: accessories={unknown_accessories}, filters={unknown_filters}"
        )
    return {
        "camera": camera,
        "mount": lens_mount,
        "compatible_lens_profiles": lenses,
        "accessories": [accessory_map[item] for item in accessories],
        "filters": [filter_map[item] for item in filters],
        "validation": "Catalog-level only; exact physical fit requires part-level data.",
    }


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(prog="pxl2000 optics")
    subparsers = parser.add_subparsers(dest="action", required=True)
    query = subparsers.add_parser("cameras")
    query.add_argument("--medium")
    query.add_argument("--use")
    query.add_argument("--year", type=int)
    query = subparsers.add_parser("period")
    query.add_argument("year", type=int)
    query = subparsers.add_parser("camera")
    query.add_argument("camera_id")
    for name in ("lenses", "filters", "accessories"):
        subparsers.add_parser(name)
    query = subparsers.add_parser("fov")
    query.add_argument("--camera")
    query.add_argument("--focal", type=float, required=True)
    query.add_argument("--sensor-width", type=float, default=36)
    query.add_argument("--sensor-height", type=float, default=24)
    query = subparsers.add_parser("rig")
    query.add_argument("--camera", required=True)
    query.add_argument("--mount", required=True)
    query.add_argument("--accessory", action="append", default=[])
    query.add_argument("--filter", action="append", default=[])
    args = parser.parse_args(argv)
    data = load_catalog()
    if args.action == "cameras":
        output = list_cameras(medium=args.medium, use=args.use, year=args.year, catalog=data)
    elif args.action == "period":
        output = period_profile(args.year, data)
    elif args.action == "camera":
        output = get_camera(args.camera_id, data)
    elif args.action in ("lenses", "filters", "accessories"):
        key = "lens_profiles" if args.action == "lenses" else args.action
        output = data[key]
    elif args.action == "fov":
        output = (
            camera_fov(args.camera, args.focal, data)
            if args.camera
            else field_of_view(args.focal, args.sensor_width, args.sensor_height)
        )
    else:
        output = build_rig(
            args.camera, args.mount, accessories=args.accessory,
            filters=args.filter, catalog=data,
        )
    print(json.dumps(output, indent=2))
    return 0


from .lens_prism import BroadcastLens, DichroicPrism

__all__ = [
    "BroadcastLens", "DichroicPrism", "CATALOG", "load_catalog", "list_cameras",
    "get_camera", "period_profile", "field_of_view", "camera_fov",
    "nd_exposure_factor", "compatible_mounts", "build_rig", "main",
]
