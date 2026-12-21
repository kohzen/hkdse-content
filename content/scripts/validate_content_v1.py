#!/usr/bin/env python3
"""Read-only checks for the additive DSE Arena content tree."""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

try:
    from jsonschema import Draft202012Validator
except ImportError as exc:
    raise SystemExit("Missing dependency. Install with: python3 -m pip install -r content/requirements-dev.txt") from exc

ROOT = Path(__file__).resolve().parents[2]
CONTENT = ROOT / "content"
BLUEPRINT_SCHEMA_PATH = CONTENT / "schema/question-blueprint.schema.json"
GENERATED_SCHEMA_PATH = CONTENT / "schema/generated-question.schema.json"

BANK_COPY_MAP = {
    "content_old/chemistry_f4.json": "content/bank/chemistry/form-4.json",
    "content_old/physics_f4.json": "content/bank/physics/form-4.json",
    "content_old/biology_f4.json": "content/bank/biology/form-4.json",
    "content_old/math_f4.json": "content/bank/mathematics-compulsory/form-4.json",
    "content_old/chi_f4.json": "content/bank/chinese-language/form-4.json",
    "content_old/csd_f4.json": "content/bank/citizenship-social-development/form-4.json",
    "content_old/m2_f4.json": "content/bank/m2/form-4.json",
    "content_old/m2_f5.json": "content/bank/m2/form-5.json",
    "content_old/M2.json": "content/bank/m2/form-6.json",
}
MANIFEST_BANK_PATHS = {
    "chem": ("content/bank/chemistry/form-4.json", "chem", "elective"),
    "phy": ("content/bank/physics/form-4.json", "phys", "elective"),
    "bio": ("content/bank/biology/form-4.json", "bio", "elective"),
    "math": ("content/bank/mathematics-compulsory/form-4.json", "math", "core"),
    "m2": ("content/bank/m2/form-4.json", "m2", "elective"),
    "chi": ("content/bank/chinese-language/form-4.json", "chi", "core"),
    "csd": ("content/bank/citizenship-social-development/form-4.json", "csd", "core"),
    "m2f5": ("content/bank/m2/form-5.json", "m2", "elective"),
    "m2f6": ("content/bank/m2/form-6.json", "m2", "elective"),
}
SUBJECT_DIRS = {
    "chem": "chemistry",
    "phys": "physics",
    "bio": "biology",
    "math": "mathematics-compulsory",
    "chi": "chinese-language",
    "csd": "citizenship-social-development",
    "m2": "m2",
}

# Known source discrepancy retained byte-for-byte in legacy and active bank copies; see migrations/v1.md.
KNOWN_CROSS_FILE_DISCREPANCIES = {
    "m2-12-q7": {"correctIndex", "solutionEn", "solutionZh"},
}

errors: list[str] = []
warnings: list[str] = []
checks: collections.Counter[str] = collections.Counter()


def fail(message: str) -> None:
    errors.append(message)


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # file errors should be reported, not hidden
        fail(f"{path.relative_to(ROOT)}: invalid/unreadable JSON: {exc}")
        return None


def schema_at(path: Path):
    schema = load_json(path)
    if schema is not None:
        try:
            Draft202012Validator.check_schema(schema)
            checks["valid schemas"] += 1
        except Exception as exc:
            fail(f"{path.relative_to(ROOT)}: invalid JSON Schema: {exc}")
    return schema


blueprint_schema = schema_at(BLUEPRINT_SCHEMA_PATH)
generated_schema = schema_at(GENERATED_SCHEMA_PATH)

# Validate the Base44 Admin manifest shape and every app-facing URL against the new bank.
manifest = load_json(CONTENT / "index.json")
if not isinstance(manifest, dict) or set(manifest) != {"subjects"} or not isinstance(manifest.get("subjects"), list):
    fail("content/index.json: expected an object with only a subjects array")
else:
    manifest_ids: list[str] = []
    for index, entry in enumerate(manifest["subjects"]):
        where = f"content/index.json:subjects[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"id", "nameEn", "nameZh", "category", "cdnUrl"}:
            fail(f"{where}: expected exactly id, nameEn, nameZh, category, and cdnUrl")
            continue
        subject_id = entry.get("id")
        if not isinstance(subject_id, str) or subject_id not in MANIFEST_BANK_PATHS:
            fail(f"{where}: unsupported subject id {subject_id!r}")
            continue
        manifest_ids.append(subject_id)
        for name_field in ("nameEn", "nameZh"):
            if not isinstance(entry.get(name_field), str) or not entry[name_field].strip():
                fail(f"{where}: {name_field} must be a non-empty string")
        bank_rel, bank_subject_id, category = MANIFEST_BANK_PATHS[subject_id]
        if entry.get("category") != category:
            fail(f"{where}: category must remain {category!r} for current app subject {subject_id!r}")
        url = entry.get("cdnUrl", "")
        parsed = urlparse(url) if isinstance(url, str) else None
        if parsed is None or parsed.hostname != "cdn.jsdelivr.net" or not parsed.path.endswith("/" + bank_rel):
            fail(f"{where}: cdnUrl must point to {bank_rel} on cdn.jsdelivr.net")
        bank_data = load_json(ROOT / bank_rel) if (ROOT / bank_rel).is_file() else None
        if bank_data is None:
            fail(f"{where}: referenced bank file is missing: {bank_rel}")
        elif bank_data.get("subjectId") != bank_subject_id:
            fail(f"{where}: bank subjectId {bank_data.get('subjectId')!r} does not match expected {bank_subject_id!r}")
    if manifest_ids != list(MANIFEST_BANK_PATHS):
        fail("content/index.json: subject IDs or order differ from the current Admin configuration")
    if len(manifest["subjects"]) == len(MANIFEST_BANK_PATHS):
        checks["manifest subject entries"] += len(manifest["subjects"])
    if len(manifest_ids) != len(set(manifest_ids)):
        fail("content/index.json: duplicate subject IDs")

# Preserve every legacy file byte-for-byte in the new bank.
legacy_qids: dict[str, list[tuple[str, dict]]] = collections.defaultdict(list)
bank_question_count = 0
for old_rel, new_rel in BANK_COPY_MAP.items():
    old_path, new_path = ROOT / old_rel, ROOT / new_rel
    if not old_path.is_file():
        fail(f"Missing legacy bank source: {old_rel}")
        continue
    if not new_path.is_file():
        fail(f"Missing bank copy: {new_rel}")
        continue
    if hashlib.sha256(old_path.read_bytes()).digest() != hashlib.sha256(new_path.read_bytes()).digest():
        fail(f"Bank copy differs from legacy source: {old_rel} -> {new_rel}")
    else:
        checks["byte-identical bank copies"] += 1
    data = load_json(new_path)
    if not isinstance(data, dict) or not isinstance(data.get("topics"), list):
        fail(f"{new_rel}: expected an object with a topics array")
        continue
    local_qids: set[str] = set()
    for topic in data["topics"]:
        topic_id = topic.get("topicId") if isinstance(topic, dict) else None
        questions = topic.get("questions", []) if isinstance(topic, dict) else []
        if not isinstance(topic_id, str) or not topic_id:
            fail(f"{new_rel}: topic missing topicId")
        if not isinstance(questions, list):
            fail(f"{new_rel}/{topic_id}: questions must be an array")
            continue
        for question in questions:
            bank_question_count += 1
            if not isinstance(question, dict):
                fail(f"{new_rel}/{topic_id}: question must be an object")
                continue
            qid = question.get("qId")
            if not isinstance(qid, str) or not qid:
                fail(f"{new_rel}/{topic_id}: question missing qId")
                continue
            if qid in local_qids:
                fail(f"{new_rel}: duplicate question ID within file: {qid}")
            local_qids.add(qid)
            legacy_qids[qid].append((topic_id, question))
            required_bilingual = ("questionEn", "questionZh", "solutionEn", "solutionZh")
            if not all(isinstance(question.get(key), str) and question[key].strip() for key in required_bilingual):
                fail(f"{new_rel}/{topic_id}/{qid}: missing non-empty bilingual question/solution fields")
            if not isinstance(question.get("options"), list) or len(question["options"]) != 4:
                fail(f"{new_rel}/{topic_id}/{qid}: expected four answer options")
            if question.get("difficulty") not in {"Easy", "Medium", "Hard"}:
                fail(f"{new_rel}/{topic_id}/{qid}: unsupported authored difficulty value")
            checks["bank questions"] += 1

# Cross-file duplicate IDs are counted separately from full-object matches. Preserve known
# source discrepancies as warnings; any new or changed discrepancy remains a hard failure.
repeated_qids = 0
exact_duplicate_objects = 0
for qid, records in legacy_qids.items():
    if len(records) > 1:
        repeated_qids += 1
        differing_fields: set[str] = set()
        reference_topic, reference_question = records[0]
        for topic_id, question in records[1:]:
            if topic_id != reference_topic:
                differing_fields.add("topicId")
            for key in set(reference_question) | set(question):
                if reference_question.get(key) != question.get(key):
                    differing_fields.add(key)
        if not differing_fields:
            exact_duplicate_objects += 1
        elif KNOWN_CROSS_FILE_DISCREPANCIES.get(qid) == differing_fields:
            warnings.append(
                f"Known legacy duplicate discrepancy {qid}: differing fields {', '.join(sorted(differing_fields))}; "
                "preserved unchanged in legacy and active copies; see migrations/v1.md"
            )
        else:
            fail(f"Repeated question ID has unexpected conflicting topic/content: {qid} ({', '.join(sorted(differing_fields))})")
checks["cross-file repeated question IDs"] = repeated_qids
checks["exact cross-file duplicate question objects"] = exact_duplicate_objects

# Validate the per-topic blueprint objects and their bank path references.
blueprint_paths = sorted((CONTENT / "blueprints/v1").rglob("*.json"))
blueprint_ids: list[str] = []
for path in blueprint_paths:
    data = load_json(path)
    if not isinstance(data, dict):
        continue
    if blueprint_schema is not None:
        validator = Draft202012Validator(blueprint_schema)
        for err in validator.iter_errors(data):
            loc = ".".join(str(part) for part in err.absolute_path) or "$"
            fail(f"{path.relative_to(ROOT)}:{loc}: {err.message}")
    bid = data.get("blueprintId")
    if isinstance(bid, str):
        blueprint_ids.append(bid)
    subject_id = data.get("subjectId")
    form = data.get("form")
    topic_id = data.get("topicId")
    if subject_id not in SUBJECT_DIRS:
        fail(f"{path.relative_to(ROOT)}: unsupported subjectId {subject_id!r}")
        continue
    expected_parent = Path(SUBJECT_DIRS[subject_id]) / f"form-{form}"
    if not path.parent.relative_to(CONTENT / "blueprints/v1").as_posix() == expected_parent.as_posix():
        fail(f"{path.relative_to(ROOT)}: path does not agree with subjectId/form {subject_id}/{form}")
    if subject_id == "m2":
        bank_rel = f"content/bank/m2/form-{form}.json"
    else:
        bank_rel = f"content/bank/{SUBJECT_DIRS[subject_id]}/form-{form}.json"
    bank_path = ROOT / bank_rel
    bank = load_json(bank_path) if bank_path.is_file() else None
    if bank is None:
        fail(f"{path.relative_to(ROOT)}: no matching form bank file {bank_rel}")
        continue
    topics = {t.get("topicId") for t in bank.get("topics", []) if isinstance(t, dict)}
    if topic_id not in topics:
        fail(f"{path.relative_to(ROOT)}: topicId {topic_id!r} absent from {bank_rel}")
    ref = data.get("syllabusReference", "")
    if not isinstance(ref, str) or "edb.gov.hk" not in ref.lower() or not any(scheme in ref for scheme in ("https://", "http://")):
        fail(f"{path.relative_to(ROOT)}: syllabusReference must cite an official EDB URL")
    bilingual = data.get("bilingualRequirements", {})
    if bilingual.get("requiredLanguages") != ["en", "zh-Hant"] or bilingual.get("meaningMustMatch") is not True or bilingual.get("preserveScientificNotation") is not True:
        fail(f"{path.relative_to(ROOT)}: bilingual requirements must include en/zh-Hant, semantic match, and notation preservation")
    if "generatedBy" in data or "provider" in data or "model" in data:
        fail(f"{path.relative_to(ROOT)}: repository blueprint must not claim model/provider provenance")
    checks["validated blueprints"] += 1

counts = collections.Counter(blueprint_ids)
for bid, count in counts.items():
    if count > 1:
        fail(f"Duplicate blueprintId {bid!r} appears {count} times")

# The generated-output schema is separate and valid as its own document.
if generated_schema is not None:
    checks["generated-question schema present"] += 1

if errors:
    print("VALIDATION FAILED")
    for error in errors:
        print(f"- {error}")
    print("\nChecks:")
    for label, value in checks.items():
        print(f"- {label}: {value}")
    raise SystemExit(1)

print("VALIDATION PASSED WITH WARNINGS" if warnings else "VALIDATION PASSED")
for label, value in checks.items():
    print(f"- {label}: {value}")
print(f"- blueprint files: {len(blueprint_paths)}")
print(f"- unique blueprint IDs: {len(blueprint_ids)}")
print(f"- bank question records (including retained cross-file M2 copies): {bank_question_count}")
if warnings:
    print("\nWarnings:")
    for warning in warnings:
        print(f"- {warning}")
