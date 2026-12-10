"""Explicit scene-export adapters for verified documented engine coordinate contracts."""
from __future__ import annotations
import json
from pathlib import Path

ENGINE_PROFILES={
    "game_engine_docs":{"coordinate_contract":"right-handed Y-up, column-major, [0,1] depth",
        "source":"https://github.com/ljrseals-dev/game-engine-docs"},
    "modern_cinema":{"coordinate_contract":"right-handed Y-up, column-major, [0,1] depth",
        "source":"https://github.com/ljrseals-dev/engine-cinema"},
}

def adapt_scene(scene: dict, engine_target: str) -> dict:
    if engine_target not in ENGINE_PROFILES:
        raise ValueError("no verified coordinate adapter for requested engine")
    if scene.get("schema")!="pxl2000.geospatial-scene/1":
        raise ValueError("unsupported PXL geospatial scene schema")
    contract=scene.get("engine_contract",{})
    if contract.get("handedness")!="right-handed" or contract.get("up_axis")!="Y":
        raise ValueError("scene coordinate contract does not match adapter")
    return {"schema":"pxl2000.engine-scene/1","target":engine_target,
        "target_source":ENGINE_PROFILES[engine_target]["source"],
        "coordinate_contract":contract,
        "layers":scene.get("engine_layers",[]),
        "building_models":scene.get("building_models",[]),
        "provenance":{"source_scene_schema":scene["schema"],
            "source_coordinate_system":scene["coordinate_system"],
            "native_renderer_execution":False}}

def export_engine_scene(scene: dict, engine_target: str, path: str | Path) -> Path:
    target=Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(adapt_scene(scene,engine_target),indent=2)+"\n",encoding="utf-8")
    return target
