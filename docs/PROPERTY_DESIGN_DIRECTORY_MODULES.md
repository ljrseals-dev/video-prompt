# Property, Design, Engineering and Directory Modules

Status: domain contracts and module registry added. No third-party listing provider, CAD/BIM engine,
fashion CAD package, directory feed or professional registry is connected by this change.

## Module map

### Commercial real estate
A provider-neutral listing record covers commercial property type, active/leased/sold state,
address and coordinates, building and lot area, asking price or lease rate, zoning, update date,
source and license. The model supports office, retail, industrial, multifamily, hospitality,
land, mixed-use and special-purpose assets. Listings must come from an authorized API, licensed
feed or user-owned source; no portal scraping or fabricated live inventory.

### Property and 3D modeling
A model-asset register references building shells, interiors, sites, terrain, fixtures and scans.
It preserves format, units, coordinate reference and SHA-256 provenance. Planned interoperability
includes IFC/IFCZIP, Revit, DWG/DXF, OBJ/FBX, glTF and USD. This metadata layer does not parse or
author those formats yet.

### Fashion design
Collection records support apparel, footwear, accessories, costume, uniforms and technical wear.
They track season, stage, materials, colorways, size range, 3D garment assets and technical-pack
references. Pattern drafting, grading, cloth simulation, fit simulation and manufacturing output
remain future adapters.

### Architecture and blueprints
A drawing register tracks discipline, drawing number, title, revision, scale, file reference,
issue date and status. Architectural, structural, civil, mechanical, electrical, plumbing,
fire-protection and landscape documents can be indexed. The system does not create permit-ready
or construction-ready drawings.

### Engineering
Project records span structural, civil, geotechnical, MEP, fire protection, environmental,
transportation and survey disciplines. Jurisdiction, applicable-code references, phase, model and
sheet links, and review status are explicit. Engineering calculations, code compliance and
professional sign-off are not supplied by these metadata contracts.

### Yellow Pages-style business directory
Business listings support public business name, category, business address, business phone,
website, listing URL and source/license provenance. Connect only through provider-authorized APIs,
licensed feeds or datasets the operator owns. No automated scraping or mass copying.

### White Pages-style professional directory
The people module is intentionally limited to public professional identity and work contact
information: display name, professional title, organization, category, work phone/email, business
address and public profile URL. It is not a private-person finder. It excludes residential
addresses, personal phone numbers, family relationships, sensitive attributes, identity
resolution/enrichment and bulk people-search workflows. Do not infer or expose personal details.

## Shared architecture

All records are strict validated Pydantic models. Provider adapters should normalize source data
into these records while preserving provider ID, source URL, retrieval timestamp, license,
attribution, and freshness. The current models include a provider and source-license field; a
future ingestion envelope should add immutable retrieval timestamps and raw-source checksums.

The ArcGIS adapter can later contribute geospatial context for a property or project, but listing
coordinates are not automatically converted into engineering survey coordinates. Keep CRS,
vertical datum, units and coordinate epoch attached to spatial assets.

## CLI

- `pxl2000 industry modules` lists supported domain modules and their implementation state.
- `pxl2000 industry policy` prints the data-use and privacy boundaries.

## Future integrations

1. Commercial listing APIs and licensed commercial property feeds.
2. IFC/Revit/DWG/DXF and glTF/USD import/export pipelines.
3. BIM coordination, clash detection and revision comparison.
4. Fashion pattern, garment CAD, grading and cloth simulation.
5. Blueprint viewer, markup, versioning and approval workflow.
6. Discipline-specific engineering calculation tools with traceable inputs and review.
7. Licensed Yellow Pages-style business directory connectors.
8. Public professional registries and opt-in work contact directories.

No live provider connection, licensed dataset, people search, BIM parser, CAD authoring,
engineering certification or fashion simulation is claimed by this implementation.
