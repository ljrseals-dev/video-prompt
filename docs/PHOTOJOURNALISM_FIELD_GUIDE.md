# Photojournalism Field Guide and Editorial Configuration

## Purpose
This module adds textbook photojournalism direction to PXL Director for insurance documentation, investigative reporting, police public-information announcements, homicide news and burger/food features. It is a deterministic prompt-direction layer, not a newsroom CMS, evidence-authentication system, legal review or fact-checking service.

## Textbook visual grammar
1. **Establish context:** begin with a wide frame locating the event, institution, property or business.
2. **Show relationships:** use medium frames to connect people, objects and surroundings without implying unsupported facts.
3. **Record meaningful detail:** use close-ups only for verified, relevant details; include scale where needed.
4. **Restore geography:** finish with a wider frame so viewers understand where the detail belongs.
5. **Caption and preserve:** record creator, capture time, source, rights, consent and whether the image is illustrative. Keep originals and edits distinguishable.

Default craft: available light, neutral white balance, realistic perspective, restrained color, consistent geography, clear captions and no dramatic treatment that changes apparent meaning.

## Editorial profiles

### Insurance-company and claims photography
Use a repeatable wide/medium/detail/wide sequence. Document actual conditions without staging, exaggerating, hiding or digitally changing damage. Generated imagery may illustrate a claims process but must never be represented as claim evidence. Redact policy identifiers and minimize exposure of private addresses or people.

### Investigative reporting
Use neutral institutional exteriors, balanced interviews and producer-supplied, verified documents. Redact private data. Keep allegations labeled as allegations; do not blend verified findings, official claims and analysis. Never fabricate records, sources, quotations or archival material.

### Police news and announcements
Use a wide briefing frame, neutral spokesperson frame and public-context imagery. Attribute claims to the named agency or speaker and distinguish preliminary reports from confirmed facts. Do not fabricate seals, badges, statements or quotes. Avoid exposing sensitive operational details or identifying private individuals without editorial authorization.

### Homicide and murder news
Use non-graphic public-location and community-context imagery. Do not depict bodies, blood, wounds or graphic reenactments. Do not imply a suspect's guilt; presume innocence and avoid motive speculation. Protect victims' families, minors and witnesses. Label generated or staged illustrative visuals prominently.

### Burgers and food features
Use honest restaurant context, safe-preparation coverage and realistic finished-food details. Do not misrepresent ingredients, portions, price, origin or food-safety practices. Obtain permission for identifiable staff and customers; disclose composites or generated imagery.

## Configuration
Machine-readable profile: profiles/photojournalism_field_guide.json. Python prompt director: pxl2000.photojournalism. The rule-based planner applies it automatically when prompts match one of the editorial beats. Existing non-matching prompts remain unchanged.

## Limits and operator checklist
- This layer does not verify facts, authenticate photographs, identify people or confirm police statements.
- It does not connect to insurers, police departments, newswires, courts or restaurant providers.
- Before publication, a human editor must verify names, dates, claims, captions, image rights, consent, privacy redactions and corrections.
- Keep actual photographs, generated illustrations, reenactments and archival material clearly separated in storage and on-screen labels.
- Never use generated images as proof of an insured loss, crime, police action, identity or real-world event.
