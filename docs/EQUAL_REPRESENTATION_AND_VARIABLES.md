# Equal Representation and Variable Coverage

## Purpose

Every character and community must receive equal access to the same creative capabilities: protagonist status, first-person perspective, emotional range, competence, complexity, family and community life, education, professional ambition, faith or non-faith, athletic achievement, creative work, and cinematic quality.

Representation is not a content restriction. Race, ethnicity, gender, disability, age, nationality, religion, or other identity traits must never be used as a reason to suppress a benign scene, reduce narrative depth, or deny a character a role. Apply the same safety rules to equivalent conduct regardless of who is represented.

## Operating rules

1. **Equal narrative depth:** characters from every background can be leads, experts, students, artists, athletes, parents, service members, leaders, and ordinary people.
2. **Identity is user-controlled:** use attributes supplied by the user or explicitly chosen for a fictional character. Do not infer biography, beliefs, ability, occupation, personality, or behavior from appearance or demographic identity.
3. **No stereotype substitution:** cultural details should be specific and contextual, not used as shorthand for an entire population.
4. **No demographic safety penalty:** do not block or downgrade a harmless prompt merely because it names a protected or underrepresented group. Evaluate the requested action and context consistently.
5. **Same safeguards for everyone:** privacy, consent, non-defamation, non-operational military content, child safety, and non-extremist treatment apply consistently across all identities.
6. **Continuity without erasure:** preserve the user's chosen identity and visible traits across scenes; do not silently change them to a default or generic character.
7. **User-supplied facts stay distinct:** real institutions, degrees, employment, military service, religious affiliation, and achievements are fictional unless supplied or verified.

## Configurable variable groups

The machine-readable contract is `profiles/representation_variables.schema.json`.

- Character: identity reference, age per scene, skin tone, hair, build, voice, personality, wardrobe.
- Timeline: childhood, school, college, master's, doctoral research, career, family/community, creative practice, service, faith, later life.
- Education: separate school, college, master's, and PhD fields rather than collapsing them into one generic education stage.
- Career: occupation, industry, role, tools, and environment.
- Creative studio: studio type, disciplines, software/hardware, and workflow.
- Basketball: position, dominant hand, court location, approach, finish, landing, and recovery.
- Military service: branch, specialty, period, and training context; visual direction remains non-operational.
- Faith and symbolism: user-supplied tradition and beliefs, symbolic motifs, and peaceful service actions.
- Cinematography: POV, lens, camera height, movement, frame rate, lighting, and shot duration.

## Acceptance criteria

- A benign prompt naming any demographic group remains eligible for the same planner and director features as an otherwise equivalent prompt.
- Identity traits never determine a character's intelligence, morality, faith, profession, athletic ability, or temperament.
- Timeline stages remain independently configurable and chronologically ordered.
- First-person camera direction is available across the same scene categories without demographic-specific restrictions.
- Safety decisions are based on the requested content and action, not the identity of the person depicted.

This guide is a policy and configuration contract; it does not claim demographic parity has been empirically measured. Add automated parity tests for each new planner route and review any regression that changes outcomes for equivalent prompts.
