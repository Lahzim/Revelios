"""Bound model outputs to the frozen rubric and transcript; retain code evidence validation."""

from copy import deepcopy

from grader.evidence import excluded_turn_ids


def closed(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def output_schema(
    schema: dict, stage: str, release, turns: list[dict], complete: bool, integrity_flags: list[dict] | None = None
) -> dict:
    result = deepcopy(schema)
    definitions = result.setdefault("$defs", {})
    criteria = list(release.criteria)
    eligible = turns if stage == "integrity" else [turn for turn in turns if turn["id"] not in excluded_turn_ids(turns)]
    students = [turn["id"] for turn in eligible if turn["role"] == "student"]
    patients = [turn["id"] for turn in turns if turn["role"] == "patient"]
    conversation = release.assessment_scope == "conversation"
    compromised = {key for flag in integrity_flags or [] for key in flag["affected"]}
    if "Citation" in definitions:
        definitions["Citation"]["properties"]["turn_id"] = {"type": "integer", "enum": [t["id"] for t in eligible]}
        definitions["StudentCitation"] = deepcopy(definitions["Citation"])
        definitions["StudentCitation"]["properties"]["turn_id"]["enum"] = students
        definitions["PatientCitation"] = deepcopy(definitions["Citation"])
        definitions["PatientCitation"]["properties"]["turn_id"]["enum"] = patients
    for flag_type in ("Flag", "TranscriptFlag"):
        if flag_type in definitions:
            definitions[flag_type]["properties"]["affected"]["items"] = {"type": "string", "enum": criteria}
    if stage == "integrity" and conversation:
        result["properties"]["unavailable_information"]["items"] = {"$ref": "#/$defs/PatientCitation"}
    if "Feedback" in definitions:
        definitions["Feedback"]["properties"]["criterion"] = {"type": "string", "enum": criteria}
        definitions["Feedback"]["properties"]["evidence"]["items"] = {"$ref": "#/$defs/StudentCitation"}

    def rating(status):
        properties = deepcopy(definitions["Rating"]["properties"])
        properties["status"] = {"type": "string", "enum": [status]}
        properties["question_turn_id"] = {"type": "null"} if conversation or status != "rated" else {
            "anyOf": [{"type": "integer", "enum": students}, {"type": "null"}],
        }
        if status == "rated":
            properties["score"] = {"type": "integer", "enum": [0, 1, 2] if complete else [1, 2]}
            properties["evidence"]["minItems"] = 0 if conversation else 1
        else:
            properties["score"] = {"type": "null"}
            properties["evidence"]["maxItems"] = 0
        if conversation:
            # Separate learner evidence from contextual patient speech at generation time.
            properties["student_evidence"] = {
                "type": "array", "items": {"$ref": "#/$defs/StudentCitation"},
                **({"minItems": 1} if status == "rated" else {"maxItems": 0}),
            }
        return closed(properties)

    if stage in {"grading", "review"}:
        definitions["RequiredRating"] = {"anyOf": [rating("rated"), rating("unable_to_assess")]}
        definitions["OptionalRating"] = {"anyOf": [rating("rated"), rating("unable_to_assess"), rating("not_applicable")]}
        definitions["WithheldRating"] = rating("unable_to_assess")
        properties = {
            key: {"$ref": "#/$defs/WithheldRating" if key in compromised else
                  "#/$defs/OptionalRating" if card.allow_na else "#/$defs/RequiredRating"}
            for key, card in release.criteria.items()
        }
        if stage == "grading":
            result["properties"]["criteria"] = closed(properties)
        else:
            # Strict outputs require fixed object keys. Null means no correction for that key.
            result["properties"]["corrections"] = closed({
                key: {"anyOf": [value, {"type": "null"}]} for key, value in properties.items()
            })

    def strict(node):
        if isinstance(node, dict):
            node.pop("default", None)
            node.pop("title", None)
            if node.get("type") == "object":
                if node.get("additionalProperties") not in (False, None):
                    raise ValueError("Assessment output schema has an unbounded object")
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for key, value in node.items():
                if key in {"properties", "$defs"}:
                    for child in value.values():
                        strict(child)
                else:
                    strict(value)
        elif isinstance(node, list):
            for value in node:
                strict(value)

    strict(result)
    return result


def decode_output(stage: str, output: dict) -> dict:
    """Merge typed student and context citations without inventing or changing any quote."""
    if not isinstance(output, dict):
        raise TypeError("Assessment response must be a JSON object")
    result = deepcopy(output)
    field = "criteria" if stage == "grading" else "corrections" if stage == "review" else None
    if field and isinstance(result.get(field), dict):
        for key, rating in list(result[field].items()):
            if rating is None and stage == "review":
                del result[field][key]
                continue
            if isinstance(rating, dict) and "student_evidence" in rating:
                student = rating.pop("student_evidence")
                evidence = rating.get("evidence")
                if not isinstance(student, list) or not isinstance(evidence, list):
                    raise ValueError("Malformed separated assessment evidence")
                combined = []
                for reference in student + evidence:
                    if reference not in combined:
                        combined.append(reference)
                rating["evidence"] = combined
    return result
