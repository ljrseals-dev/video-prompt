# Camera Heritage, Digital Cinema and Period Production

The offline catalog spans early 35mm, 16mm documentary systems, studio film cameras,
large-format film, modern digital cinema, broadcast classes and specialty systems.

## Data integrity

- Manufacturer profiles cite public manufacturer material where available.
- Historical and family-level records are labeled as such, not complete engineering sheets.
- Missing sensor dimensions remain missing; generic film-gate values are explicitly approximate.
- Mount compatibility is catalog-level, not proof of flange depth, adapter availability,
  image-circle coverage, clearance, power, payload or rental availability.
- Camera-look profiles are artistic emulation, not claims of calibrated film/sensor equivalence.

## CLI

    pxl2000 optics cameras
    pxl2000 optics cameras --medium Digital
    pxl2000 optics period 1940
    pxl2000 optics period 1985
    pxl2000 optics period 2026
    pxl2000 optics camera arri_alexa35
    pxl2000 optics lenses
    pxl2000 optics filters
    pxl2000 optics accessories
    pxl2000 optics fov --camera sony_venice2 --focal 50
    pxl2000 optics fov --focal 35 --sensor-width 36 --sensor-height 24
    pxl2000 optics rig --camera arri_alexa35 --mount LPL --accessory matte_box --filter nd_09

## Python API

    from pxl2000.optics import list_cameras, period_profile, camera_fov, build_rig
    cameras = list_cameras(medium="Digital")
    period = period_profile(1940)
    fov = camera_fov("sony_venice2", 50)
    rig = build_rig("arri_alexa35", "LPL", accessories=["matte_box"])

Period mode returns a curated shortlist overlapping the selected year. It is not exhaustive.
Verify exact release dates, production-year availability, lens stock, film stock and workflow
before claiming strict historical accuracy. Overlapping periods are intentional.

## Scope boundary

This is a metadata catalog and deterministic optics utility. It does not simulate film
chemistry, sensor spectral response, lens aberrations, rolling-shutter readout, a physical
camera body or renderer execution. Those require calibrated measurements and exact SKUs.
