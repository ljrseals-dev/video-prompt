# Technical Notes

## Historical Anchor: US Patent 4,875,107

Inventor: James C. Wickstead (Wickstead Design Associates)  
Filed: 4 Dec 1986 · Issued: 17 Oct 1989

Key points used as the DNA of this model:
- Frame-transfer CCD, 120 columns × 90 rows
- ~15 frames per second
- Custom timing / AGC / framestore ASIC (LA7306M in the real hardware)
- Simple aspheric lens + IR-blocking filter
- FM modulation onto compact audio cassette

## Modern Scaling Choices

| Original              | This System                          |
|-----------------------|--------------------------------------|
| 1 mono CCD            | 3 independent CCDs (R, G, B)         |
| 120 × 90              | 1920 × 1080 (configurable)           |
| ~15 fps               | 24 / 30 / 60 fps capable             |
| Cassette only         | Cassette (heritage) + Memory Card    |
| Built-in mic          | Full microphone model + processing   |
| RF output             | Digital frames + audio + metadata    |

## Noise & Sensor Model

Each `CCDChannel` implements:
- Photon shot noise
- Read noise
- Dark current
- Photo-response non-uniformity (PRNU)
- Quantum efficiency (QE)
- Full-well capacity
- Analog gain → digital conversion

## Optical Path

1. `BroadcastLens` – aspheric-inspired transmission, vignetting, aperture effects
2. `DichroicPrism` – ideal color separation into R/G/B paths
3. Independent sensors capture each channel

## Storage Paths

- **CassetteTape**: downscales, applies PXL-style post-process (blur, lag, borders, posterization), stores low-res frames + audio
- **MemoryCard**: stores full-resolution RGB + metadata

## Extending

- Change resolution in `ThreeCCD` / `FullBroadcastCamera`
- Add 4K mode by setting height/width
- Replace the simple cassette FM approximation with a more accurate signal model
- Feed the heritage path into generative-video style transfer pipelines

## Video mode (v0.2)

See `docs/VIDEO_SYSTEM.md`. The stills classes above are unchanged in behaviour except for
fixes (stable PRNU seed, vectorised mic filter, real posterisation, edge-safe blur).
`VideoCamera` adds fixed physical exposure, auto-gain, white balance, a temporal PXL look,
and streaming mp4 output.
