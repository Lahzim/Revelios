"""Bound model outputs to the frozen rubric and transcript; retain code evidence validation."""

from copy import deepcopy

from grader.evidence import INQUIRY_CRITERIA, OMISSION_CRITERIA, bare_opening_turn_ids, excluded_turn_ids


def closed(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def supports_strict_output(schema: dict) -> bool:
    """Check the object unions used by the bound-citation and review schemas."""
    definitions = schema.get("$defs", {})

    def compatible(node):
        if isinstance(node, list):
            return all(compatible(child) for child in node)
        if not isinstance(node, dict):
            return True
        if node.get("enum") == []:
            return False
        if "anyOf" in node:
            # Strict generation cannot disambiguate object alternatives with the
            # same first field, such as citations for two different turns.
            if node.get("type") == "object":
                return False
            first_keys = []
            for option in node["anyOf"]:
                if "$ref" in option:
                    option = definitions.get(option["$ref"].rsplit("/", 1)[-1], option)
                if option.get("type") == "object":
                    first_keys.append(next(iter(option.get("properties", {})), None))
            if len(first_keys) != len(set(first_keys)):
                return False
        return all(compatible(value) for value in node.values())

    return compatible(schema)


def quotation_choices(text: str, limit: int = 120) -> list[str]:
    """Deterministic, verbatim source spans. No model-generated quotation text."""
    if limit < 1:
        raise ValueError("Quotation length must be positive")
    choices = []
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + 1, end + 1)
            if boundary > start:
                end = boundary
        quote = text[start:end].strip()
        if quote and quote not in choices:
            choices.append(quote)
        start = end
    return choices


def output_schema(
    schema: dict, stage: str, release, turns: list[dict], complete: bool, integrity_flags: list[dict] | None = None,
    *, graded_criteria: dict | None = None,
) -> dict:
    result = deepcopy(schema)
    definitions = result.setdefault("$defs", {})
    criteria = list(release.criteria)
    as_recorded = getattr(release, "transcript_policy", "verified") == "as_recorded"
    complete = complete or as_recorded
    eligible = turns if stage == "integrity" else [
        turn for turn in turns if turn["id"] not in excluded_turn_ids(turns, as_recorded=as_recorded)
    ]
    students = [turn["id"] for turn in eligible if turn["role"] == "student"]
    patients = [turn["id"] for turn in eligible if turn["role"] == "patient"]
    conversation = release.assessment_scope == "conversation"
    compromised = {key for flag in integrity_flags or [] for key in flag["affected"]}
    if as_recorded and conversation and len(patients) < 2 and "integrity_flags" in result["properties"]:
        result["properties"]["integrity_flags"]["maxItems"] = 0
    # Keep the response proportional to the assessment. A strict object alone does not
    # stop the decoder from emitting the same evidence item thousands of times.
    for name in ("Flag", "TranscriptFlag"):
        if name in definitions:
            definitions[name]["properties"]["affected"]["maxItems"] = len(criteria)
            if as_recorded and conversation:
                # Recording defects are provenance notes in this policy, not
                # student-performance failures. Actual contradictions still block.
                definitions[name]["properties"]["reason"]["enum"] = ["contradiction"]
                definitions[name]["properties"]["evidence"].update(
                    items={"$ref": "#/$defs/PatientCitation"}, minItems=2, maxItems=2,
                )
    if "Feedback" in definitions:
        definitions["Feedback"]["properties"]["evidence"]["maxItems"] = 1
    if "DiagnosisClaim" in definitions:
        definitions["DiagnosisClaim"]["properties"]["prior_evidence"]["maxItems"] = 4
        definitions["DiagnosisClaim"]["properties"]["source_ids"]["maxItems"] = len(release.sources)
        definitions["DiagnosisClaim"]["properties"]["source_ids"]["items"] = {
            "type": "string", "enum": list(release.sources),
        }
    for name, limit in {
        "integrity_flags": 6,
        "diagnosis_claims": max(1, len(students)),
        "available_fact_indices": len(release.facts_and_disclosure),
        "unavailable_information": len(patients),
        "reason_codes": 3,
    }.items():
        if name in result["properties"]:
            field = result["properties"][name]
            field["maxItems"] = min(field.get("maxItems", limit), limit)
    if "Citation" in definitions:
        definitions["Citation"]["properties"]["turn_id"] = {"type": "integer", "enum": [t["id"] for t in eligible]}
        definitions["StudentCitation"] = deepcopy(definitions["Citation"])
        definitions["StudentCitation"]["properties"]["turn_id"]["enum"] = students
        definitions["PatientCitation"] = deepcopy(definitions["Citation"])
        definitions["PatientCitation"]["properties"]["turn_id"]["enum"] = patients
        # Couple the quote to its turn, rather than allowing independent choices.
        # Shared definitions keep each literal quotation in the schema only once.
        bindings = {}
        for turn in eligible:
            name = f"EvidenceTurn{turn['id']}"
            definitions[name] = closed({
                "turn_id": {"type": "integer", "enum": [turn["id"]]},
                "quote": {"type": "string", "enum": quotation_choices(turn["text"])},
            })
            bindings[turn["id"]] = {"$ref": f"#/$defs/{name}"}
        for name, ids in (("Citation", [t["id"] for t in eligible]),
                          ("StudentCitation", students), ("PatientCitation", patients)):
            if ids:
                definitions[name]["anyOf"] = [bindings[turn_id] for turn_id in ids]
    if "DiagnosisClaim" in definitions:
        claim = definitions["DiagnosisClaim"]["properties"]
        claim.pop("turn_id")
        claim.pop("quote")
        claim["statement"] = {"$ref": "#/$defs/StudentCitation"}
        if not any(source.kind == "clinical" for source in release.sources.values()):
            claim["interpretation"]["enum"] = ["unsupported_claim", "insufficient_evidence"]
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
            # Server-owned null fields are not a generation task. The saved response
            # stalled into whitespace at a forced-null question_turn_id field.
            properties.pop("score")
            properties["evidence"]["maxItems"] = 0
        if conversation or status != "rated":
            properties.pop("question_turn_id")
        if conversation:
            # Separate learner evidence from contextual patient speech at generation time.
            properties["student_evidence"] = {
                "type": "array", "items": {"$ref": "#/$defs/StudentCitation"},
                **({"minItems": 1} if status == "rated" else {"maxItems": 0}),
            }
            properties["evidence"]["items"] = {"$ref": "#/$defs/PatientCitation"}
        return closed(properties)

    if stage in {"grading", "review"}:
        if stage == "review" and "reason_codes" in result["properties"]:
            reasons = ["unsupported_evidence", "rubric_misapplication", "unresolved_contradiction", "incomplete_assessment"]
            if (as_recorded and graded_criteria and set(graded_criteria) == set(release.criteria)
                    and not compromised and all(
                        rating.get("status") == "rated" or (
                            release.criteria[key].allow_na and rating.get("status") == "not_applicable"
                        ) for key, rating in graded_criteria.items()
                    )):
                # Interview/capture completeness is distinct from whether all
                # rubric judgments are present. Other validity failures can reject.
                reasons.remove("incomplete_assessment")
            result["properties"]["reason_codes"]["items"] = {
                "type": "string", "enum": reasons,
            }
        # These automatic cards assess observable student inquiry/communication.
        # Missing patient answers do not make an omitted question unassessable.
        observable_complete = (conversation and release.rubric_version.startswith("automatic-flow-")
                               and complete and bool(students)
                               and not any(t["role"] == "student" and t["id"] in excluded_turn_ids(turns, as_recorded=as_recorded)
                                           for t in turns))
        definitions["RequiredRating"] = {"anyOf": [rating("rated")] + (
            [] if observable_complete else [rating("unable_to_assess")]
        )}
        definitions["OptionalRating"] = {"anyOf": [rating("rated"), rating("unable_to_assess"), rating("not_applicable")]}
        definitions["WithheldRating"] = rating("unable_to_assess")
        only_opening = (as_recorded and observable_complete and set(students) <= bare_opening_turn_ids(release, turns))
        explicit_omissions = as_recorded and release.prompt_version == "automatic-flow-16"
        known_omission_keys = OMISSION_CRITERIA if explicit_omissions else INQUIRY_CRITERIA
        if only_opening:
            zero = rating("rated")
            zero["properties"]["score"]["enum"] = [0]
            definitions["NoInquiryRating"] = zero
        properties = {
            key: {"$ref": "#/$defs/WithheldRating" if key in compromised else
                  "#/$defs/NoInquiryRating" if only_opening and key in known_omission_keys else
                  "#/$defs/OptionalRating" if card.allow_na else "#/$defs/RequiredRating"}
            for key, card in release.criteria.items()
        }
        if stage == "grading":
            result["properties"]["criteria"] = closed(properties)
        else:
            if "criterion_reviews" in result["properties"]:
                # A correction belongs to its decision. Parallel maps allowed a
                # real response to accept/withhold a criterion while replacing it.
                # Make those contradictory combinations impossible to generate.
                result["properties"].pop("corrections", None)
                definitions["CriterionDecision"]["properties"]["decision"]["enum"] = ["accept", "withhold"]
                definitions["CriterionDecision"]["properties"]["rationale"]["maxLength"] = 160
                definitions["ContentDecision"]["properties"]["rationale"]["maxLength"] = 160
                definitions["AcceptedCriterionDecision"] = deepcopy(definitions["CriterionDecision"])
                definitions["AcceptedCriterionDecision"]["properties"]["decision"]["enum"] = ["accept"]
                current_scope = as_recorded and release.prompt_version in {"automatic-flow-15", "automatic-flow-16"}
                definitions["OmittedCriterionDecision"] = deepcopy(definitions["CriterionDecision"])
                definitions["OmittedCriterionDecision"]["properties"]["decision"]["enum"] = ["omitted"]
                decisions = {}
                for key, value in properties.items():
                    if current_scope and only_opening and key in known_omission_keys and key not in compromised:
                        decisions[key] = {"$ref": "#/$defs/AcceptedCriterionDecision"}
                        continue
                    name = "Corrected" + value["$ref"].split("/")[-1]
                    definitions[name] = closed({
                        "decision": {"type": "string", "enum": ["correct"]},
                        "rationale": {"type": "string", "minLength": 1, "maxLength": 160},
                        "correction": value,
                    })
                    decision_type = "AcceptedCriterionDecision" if current_scope and release.criteria[key].allow_na else "CriterionDecision"
                    decisions[key] = {"anyOf": [
                        {"$ref": "#/$defs/" + decision_type}, {"$ref": "#/$defs/" + name},
                    ]}
                    if explicit_omissions and observable_complete and key in OMISSION_CRITERIA and key not in compromised:
                        decisions[key]["anyOf"].append({"$ref": "#/$defs/OmittedCriterionDecision"})
                result["properties"]["criterion_reviews"] = closed(decisions)
            else:
                # Legacy strict outputs use fixed keys; null means unchanged.
                result["properties"]["corrections"] = closed({
                    key: {"anyOf": [value, {"type": "null"}]} for key, value in properties.items()
                })

    def strict(node):
        if isinstance(node, dict):
            node.pop("default", None)
            node.pop("title", None)
            if node.get("type") == "array":
                node.setdefault("maxItems", 2)
            if node.get("type") == "string" and "enum" not in node:
                node["maxLength"] = min(node.get("maxLength", 240), 240)
            if "quote" in node.get("properties", {}):
                node["properties"]["quote"]["maxLength"] = 120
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
    # Replacing generic ratings can leave large unreachable Pydantic definitions.
    # Keep only the definitions the response can actually use, without dropping
    # any transcript, source, rubric or reachable generation constraint.
    used = set()

    def referenced(node):
        if isinstance(node, dict):
            ref = node.get("$ref", "")
            if ref.startswith("#/$defs/"):
                name = ref.split("/")[-1]
                if name not in used:
                    used.add(name)
                    referenced(definitions[name])
            for key, child in node.items():
                if key != "$defs":
                    referenced(child)
        elif isinstance(node, list):
            for child in node:
                referenced(child)

    referenced(result)
    result["$defs"] = {name: value for name, value in definitions.items() if name in used}
    return result


def decode_output(stage: str, output: dict) -> dict:
    """Merge typed student and context citations without inventing or changing any quote."""
    if not isinstance(output, dict):
        raise TypeError("Assessment response must be a JSON object")
    result = deepcopy(output)
    if stage == "review" and isinstance(result.get("criterion_reviews"), dict):
        linked = {key: decision for key, decision in result["criterion_reviews"].items()
                  if isinstance(decision, dict) and "correction" in decision}
        if linked:
            if "corrections" in result:
                raise ValueError("Ambiguous linked and parallel review corrections")
            result["corrections"] = {}
            for key, decision in linked.items():
                if decision.get("decision") != "correct":
                    raise ValueError("Only a correct decision may contain a replacement")
                result["corrections"][key] = decision.pop("correction")
    field = "criteria" if stage == "grading" else "corrections" if stage == "review" else None
    if field and isinstance(result.get(field), dict):
        for key, rating in list(result[field].items()):
            if rating is None and stage == "review":
                del result[field][key]
                continue
            if isinstance(rating, dict) and "student_evidence" in rating:
                rating.setdefault("question_turn_id", None)
                student = rating.pop("student_evidence")
                evidence = rating.get("evidence")
                if not isinstance(student, list) or not isinstance(evidence, list):
                    raise ValueError("Malformed separated assessment evidence")
                combined = []
                for reference in student + evidence:
                    if reference not in combined:
                        combined.append(reference)
                rating["evidence"] = combined
            if isinstance(rating, dict) and rating.get("status") in {"unable_to_assess", "not_applicable"}:
                rating.setdefault("score", None)
                rating.setdefault("question_turn_id", None)
    for claim in result.get("diagnosis_claims", []):
        if isinstance(claim, dict) and "statement" in claim:
            if "turn_id" in claim or "quote" in claim:
                raise ValueError("Ambiguous diagnostic statement citation")
            statement = claim.pop("statement")
            if not isinstance(statement, dict) or set(statement) != {"turn_id", "quote"}:
                raise ValueError("Malformed diagnostic statement citation")
            claim.update(statement)
    return result
