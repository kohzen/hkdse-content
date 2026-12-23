# DSE Arena blueprint expansion guide

This guide explains how to add a question-generation blueprint to the active content repository. A blueprint is a specification for generating a family of questions; it is not a question, a bank record, or a generated output.

## Active layout

Keep new blueprints under the versioned active tree:

```text
content/blueprints/v1/<subject-folder>/form-<4|5|6>/<topicId>.json
```

Use one JSON file per topic. The filename must exactly match the topic ID, including punctuation and hyphens. Examples already in the repository:

```text
content/blueprints/v1/chemistry/form-4/chem-5.json
content/blueprints/v1/physics/form-4/phys-3.json
content/blueprints/v1/physics/form-4/phys-5.json
content/blueprints/v1/mathematics-compulsory/form-4/math-1.json
content/blueprints/v1/mathematics-compulsory/form-4/math-7.json
content/blueprints/v1/m2/form-4/m2-1.json
content/blueprints/v1/m2/form-4/m2-5.json
```

Do not add blueprints under `content/bank/` or `content_old/`. `content/bank/` contains authored questions; `content_old/` is the legacy archive. The active `content/index.json` manifest lists subject bank URLs, not blueprint URLs. Do not add a blueprint to the bank manifest as if it were a subject bank.

## Subject IDs and folders

App IDs, bank IDs, and directory names are not always identical. Keep the blueprint's `subjectId` consistent with the corresponding bank's `subjectId`, and use the repository folder convention:

| App/manifest ID | Bank/blueprint `subjectId` | Blueprint folder |
| --- | --- | --- |
| `chem` | `chem` | `chemistry` |
| `phy` | `phys` | `physics` |
| `bio` | `bio` | `biology` |
| `math` | `math` | `mathematics-compulsory` |
| `m2` | `m2` | `m2` |

Some manifest entries such as `m2f5` and `m2f6` refer to separate bank groupings, not new M2 subjects. Do not infer a blueprint's subject ID, form, or path from a manifest ID alone. Check the bank topic IDs, existing blueprint conventions, and the approved syllabus mapping. In particular, do not assume an M2 blueprint belongs under `form-5` merely because a bank URL is the Form 5 file.

## Before writing a blueprint

1. Confirm that the topic ID exists in the relevant active bank and record the canonical subject ID and intended form grouping.
2. Verify the learning objective against the cited official Hong Kong curriculum guide and cite the exact unit/objective/page, not just the guide title. Do not infer curriculum coverage from a bank filename or topic title.
3. Define the learning objective, concepts, cognitive demand, question format, and difficulty range precisely. Keep the task within the cited syllabus scope.
4. Specify how a generated question should be varied without changing the assessed objective. Do not copy an existing bank stem or solution into the blueprint.
5. Design plausible distractors around identifiable misconceptions and state how to check that exactly one option is correct.
6. Require equivalent English and Traditional Chinese content (`en` and `zh-Hant`); preserve mathematical/scientific notation, units, signs, and indices.
7. Do not put fixed generated questions or provider claims in a blueprint. Add examples only if they are genuinely human-reviewed and explicitly labelled as such.

## Required schema and fields

Every file must validate against `content/schema/question-blueprint.schema.json` (schema version `1.0.0`). The required top-level fields are:

- `schemaVersion`, `blueprintId`, `subjectId`, `form`, `topicId`, `syllabusReference`
- `learningObjectives`, `concepts`, `cognitiveDemand`, `formats`, `difficultyRange`
- `stemRules`, `answerRequirements`, `distractorStrategies`, `variationDimensions`
- `bilingualRequirements`, `validationRules`, `avoidPatterns`, `examples`

The required bilingual settings are `requiredLanguages: ["en", "zh-Hant"]`, `meaningMustMatch: true`, and `preserveScientificNotation: true`. Keep `examples` as an empty array unless every example has been human-reviewed and includes the schema-required review label/status.

The separate `content/schema/generated-question.schema.json` validates the payload returned by the question generator. Do not merge the generated-question shape into the blueprint or modify either schema casually. Schema changes require coordinated versioning and updates to the validator and migration notes.

## Add and validate

From the repository root:

```sh
python3 -m pip install -r content/requirements-dev.txt
python3 content/scripts/validate_content_v1.py
```

Before considering a new blueprint complete, confirm that:

- JSON parses and the blueprint schema passes;
- `blueprintId` is unique;
- `subjectId`, `form`, and `topicId` match the intended bank topic and its grouping;
- the official syllabus reference supports every objective and constraint;
- both languages communicate the same task and preserve notation;
- answer requirements, distractors, and validation rules make one defensible correct answer possible;
- the app's blueprint resolver can discover this exact path for both a single-topic request and an all-topics request.

The validator is read-only; it reports results and does not edit files. Do not treat a validation pass as a substitute for subject-matter review.

## How the app should discover blueprints

The Base44 app must read blueprint files from `content/blueprints/v1/`, not from the subject-bank manifest and not from the legacy flat `content_old/question_blueprints.json`. For a topic request, match the canonical subject ID, form grouping, and exact topic ID. For an all-topics request, enumerate the matching subject/form blueprint files and pass only validated matching blueprints to the generator. Cache repository tree metadata rather than fetching the full tree for every student request.

If no matching blueprint exists, report that state accurately and use the app's explicitly defined authored-bank fallback. Never log a Gemini generation when the blueprint was not found or no Gemini request was made. The current blueprint inventory is intentionally partial: absence of a blueprint is not evidence that a topic is out of syllabus, and new coverage must be reviewed rather than guessed.
