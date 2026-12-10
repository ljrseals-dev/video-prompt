# Camera Subject Field Guide

This guide adds four subject-specific camera systems to the prompt planner: domino computing and toppling sequences, aerial/drone photography, baby-monitor camera demonstrations, and Western cinematography.

## Textbook coverage grammar

Use a four-beat sequence: establish geography; show the subject's relationship to its environment; capture the decisive detail; return to a wide frame that resolves the action. Preserve lens perspective, exposure, screen direction, scale and subject continuity across cuts.

## Domino computing and falling-domino tracking

Treat the chain as a sequence of discrete physical state changes. Begin with a locked overhead master so the entire path, tile count, spacing and destination are visible. Cut to a low side-on tracking view for the propagation front, then a high-frame-rate close-up for contact and rotation, and return overhead for completion. For computational or scientific claims, record actual frame timing and sensor data; generated imagery alone is not proof of a measured result. Keep camera equipment outside the path and do not alter tile spacing between shots.

## Aerial photography and drone cameras

Use high wide establishing views, controlled oblique approaches, stable top-down passes and a slow pull-away. Keep horizon, altitude impression and geographic continuity coherent. Before flight, the operator must verify current local aviation requirements, airspace authorization, registration and remote-identification rules where applicable, visual-line-of-sight obligations, and restrictions around people, emergency response, wildlife and sensitive sites. Respect privacy and property boundaries. No stalking, covert recording or unlawful flight over people. This prompt profile does not itself authorize a flight.

## Baby cameras and infant monitors

Treat these as privacy-first product demonstrations. Use an empty nursery or doll rather than an identifiable infant; show device placement outside the crib, fictional monitor UI, privacy shutter and caregiver-facing controls. Never place a device, cord or mount in the crib or within an infant's reach. Do not make unsafe-sleep claims or substitute the camera for safe caregiver supervision. Recommend unique passwords, current firmware, encryption and access controls; minimize cloud sharing and audio retention; obtain guardian consent; never depict covert surveillance as acceptable.

## Western cinematography

Use classic Western visual grammar: extreme-wide landscapes, deliberate blocking and eyelines, patient medium two-shots, natural-light close-ups and wide resolving tableaux. Maintain consistent screen direction, horizon, wardrobe, props, architecture and period vehicles. Keep anachronisms intentional. Prop firearms should be non-operational and handled only under qualified production safety procedures. Avoid presenting fictional scenes as documentary history.

## Configuration and integration

Machine-readable profiles: `profiles/camera_subject_field_guide.json`. Python prompt director: `pxl2000.camera_subjects`. The rule-based planner appends the matching four-beat direction and safeguards when a prompt matches one of the categories. Non-matching prompts remain unchanged.

This is prompt direction and production guidance, not a drone flight authorization, infant-safety certification, scientific validation or historical fact-checking service.
