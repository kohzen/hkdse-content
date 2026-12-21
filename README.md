# DSE Arena question data, version 1

`content_v1/` is an additive, reviewable question-data layout. The app consumes it through the Base44 Admin manifest and subject URLs after the repository change lands on `main`; no app code is changed here. Legacy `content/` files remain intact for rollback.

## Separate authored questions from generation blueprints

- `bank/` holds byte-for-byte copies of human-authored question source files. Preserve their question IDs and content. Do not put generated outputs here.
- `blueprints/v1/` holds instructions for generating a family of questions. A blueprint describes learning goals, constraints and variation dimensions. It is not a fixed question or question bank.
- `schema/question-blueprint.schema.json` validates blueprints.
- `schema/generated-question.schema.json` validates a generated-question payload. It does not identify the model or provider that produced an item. Runtime provenance belongs in server-side logs, not repository fields.
- `migrations/v1.md` records old-to-new paths, field mappings, compatibility notes and unresolved coverage.
- `index.json` follows the subject-manifest shape required by Base44 Admin and points to the v1 bank copies.
- `scripts/validate_content_v1.py` checks JSON, schema conformance, manifest entries, IDs, topic links, bank copy fidelity, and bilingual fields.

The current bank is retained at its original `content/` paths as well as copied here. All nine subject files were copied without transformation. Their total is 448 question records when counting the consolidated M2 file and the overlapping Form 4/Form 5 files. M2 has 104 question IDs repeated across files: 103 are object-identical, while `m2-12-q7` has differing answer-index and solution fields in the Form 5 and consolidated legacy records. The validator reports this unchanged source discrepancy as a warning; see `migrations/v1.md`. Do not deduplicate or re-key these records as part of this migration.

The legacy combined file has eight blueprint records. Seven are represented as active v1 blueprints: one Chemistry, two Physics, two compulsory Mathematics and two M2. The legacy Chemistry atomic-radius objective is withheld because the cited official guide does not support the stated trend and mechanism; see `migrations/atomic-radius-review.md`. Other source topics remain unmapped. A topic is not covered by a blueprint merely because its title appears in the bank. Add coverage only after review against the cited official curriculum guide.

## Generation guidance

For any prompt that uses a blueprint, require the generator to:

1. Stay within the cited syllabus reference and measurable learning objective.
2. Produce one defensible correct answer and a worked explanation.
3. Use distractors tied to likely misconceptions, not arbitrary wrong answers.
4. Vary context, values, representation or reasoning steps without changing the assessed objective.
5. Produce English and Traditional Chinese with matching meaning, and preserve mathematical and scientific notation.
6. Avoid copying blueprint examples or near-duplicate stems. Examples, if added, must be labelled human-reviewed and must never be copied verbatim.
7. Return only fields in the generated-question schema. Do not add claims about Gemini or another provider; record model provenance in runtime logs.

## Add a bank subject or topic

1. Add the authored source file under `bank/<subject-slug>/form-<n>.json` using the existing bank field names and stable IDs.
2. Add the subject and topic identifiers to the migration inventory. Keep source IDs unchanged.
3. Add a topic-specific blueprint only after confirming its subject ID, topic ID, form grouping and official syllabus section. Do not infer topics from a textbook title alone.
4. Keep all files for that subject in the same folder. Do not combine a large subject into one blueprint file; use one JSON file per topic.
5. Run the validation command and have a human review the syllabus mapping, bilingual meaning and pedagogical rules.

## Validate files

From the repository root:

```sh
python3 -m pip install -r content_v1/requirements-dev.txt
python3 content_v1/scripts/validate_content_v1.py
```

The validator is intentionally read-only. It reports failures and any documented legacy-data warning; it never edits files. A warning is not a bank correction or semantic review.

## Version schema changes

Schema versions use semantic versioning. Use a patch version for clarifications that do not change valid data, a minor version for backward-compatible optional additions, and a major version when required fields or field meaning change. Keep old schema files available when old blueprints still use them. Update blueprint `schemaVersion`, migration notes and validators together.

## Review a blueprint

Review stable IDs and topic links first. Then verify the cited curriculum section, objective scope, cognitive demand, question format and difficulty range. Check whether distractors reflect genuine misconceptions and whether variation preserves the objective. Review English and Traditional Chinese independently for equivalent meaning, including units, signs, symbols and scientific notation. Confirm that the record contains no fixed generated question and makes no unsupported provider-provenance claim.

## Compatibility and legacy references

`content_v1/index.json` uses the Admin-required `{ "subjects": [{ "id", "nameEn", "nameZh", "category", "cdnUrl" }] }` shape and points at all nine v1 bank files. As part of rollout, set the Base44 Admin master manifest URL to this file and switch each existing subject source to its matching URL in the manifest. The old `content/index.json` remains unchanged with its legacy shape and absent-file references; it is retained only as a rollback source and is no longer the intended live manifest.

The repository uses `subjectId: "phys"` in the Physics bank, while the Admin subject ID is `"phy"`. The manifest preserves both values exactly as expected by the existing app. Do not normalize them without a separately reviewed compatibility decision.

## Official curriculum guides used for mapped blueprints

- Chemistry: Education Bureau, *Chemistry Curriculum and Assessment Guide (Secondary 4–6)*, 2007, updated June 2018: <https://www.edb.gov.hk/attachment/en/curriculum-development/kla/science-edu/Chem_C_and_A_Guide_updated_Eng_22082018.pdf>
- Physics: Education Bureau, *Physics Curriculum and Assessment Guide (Secondary 4–6)*, 2007, updated November 2015: <https://www.edb.gov.hk/attachment/en/curriculum-development/kla/science-edu/Phy_C_and_A_Guide_updated_e_20151126.pdf>
- Mathematics, including Extended Part Module 2: Education Bureau, *Mathematics Curriculum and Assessment Guide (Secondary 4–6)*, 2007, updated November 2026: <https://www.edb.gov.hk/attachment/en/curriculum-development/kla/ma/curr/CA_2017_e_202611.pdf>

The official guides describe the senior-secondary curriculum. The `form` value in each blueprint follows the source bank’s app grouping; it does not claim the cited guide assigns a topic exclusively to that form.
