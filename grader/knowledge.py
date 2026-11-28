"""Curated educational resources and offline station-release compilation."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from grader.resource_catalog import CATALOG_VERSION, DRAFT_CARDS, SOURCES

Text = Annotated[str, Field(min_length=1, max_length=1000)]


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: Text
    url: Text
    version: Text
    locator: Text
    kind: Literal["curriculum", "instrument", "communication", "research", "clinical"]
    purpose: Literal[
        "rubric_guidance", "curriculum_alignment", "conditional_guidance", "calibration_only", "clinical_reference"
    ]
    summary: Text
    scope_limits: Text
    rights: Text
    verified_on: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")] = "2026-11-28"


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    resource_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    approver: Text
    approved_on: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    rights_record: Text
    rationale: Text

    @field_validator("approved_on")
    @classmethod
    def valid_date(cls, value):
        date.fromisoformat(value)
        return value


class ApprovedResource(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    resource: Resource
    approval: Approval

    @model_validator(mode="after")
    def check_digest(self):
        if self.approval.resource_sha256 != digest(self.resource.model_dump()):
            raise ValueError("Approval refers to different resource content")
        return self


class ResourcePack(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Text
    resources: Annotated[dict[Text, ApprovedResource], Field(min_length=1)]


def research_pack() -> dict:
    records = {key: Resource.model_validate(value).model_dump() for key, value in SOURCES.items()}
    return {
        "version": CATALOG_VERSION,
        "status": "draft_for_educator_review",
        "sources": records,
        "resource_sha256": {key: digest(value) for key, value in records.items()},
        "criteria": DRAFT_CARDS,
        "approval_schema": Approval.model_json_schema(),
    }


def compile_release(station: dict, approvals: dict):
    """Enrich a real station without changing its anchors or case truth."""
    from grader.assessment import Release

    release = Release.model_validate(station)
    if "TODO(medical)" in json.dumps(release.model_dump()):
        raise ValueError("Resolve station medical placeholders before compiling a release")
    pack = research_pack()
    selected = {source for card in release.criteria.values() for source in card.source_ids if source in SOURCES}
    if not selected:
        raise ValueError("The station has no criterion mapped to this resource catalog")
    resources = {}
    for source_id in sorted(selected):
        if source_id not in approvals:
            raise ValueError(f"Missing educator resource approval for {source_id}")
        resources[source_id] = ApprovedResource(
            resource=Resource.model_validate(pack["sources"][source_id]),
            approval=Approval.model_validate(approvals[source_id]),
        )
    data = release.model_dump()
    data["resource_pack"] = ResourcePack(version=CATALOG_VERSION, resources=resources).model_dump()
    data["source_version"] = CATALOG_VERSION
    for source_id, reviewed in resources.items():
        resource, approval = reviewed.resource, reviewed.approval
        data["sources"][source_id] = {
            "version": resource.version,
            "locator": resource.locator,
            "rights": approval.rights_record,
            "rationale": approval.rationale,
            "approver": approval.approver,
            "kind": resource.kind,
            "validation_status": "approved",
            "resource_sha256": approval.resource_sha256,
        }
    return Release.model_validate(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")
    catalog = sub.add_parser("catalog", help="Export records, digests and draft criterion cards")
    catalog.add_argument("--output", type=Path)
    compiler = sub.add_parser("compile", help="Compile reviewed resources into an existing station release")
    compiler.add_argument("--release", type=Path, required=True)
    compiler.add_argument("--approvals", type=Path, required=True)
    compiler.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "compile":
            result = compile_release(
                json.loads(args.release.read_text(encoding="utf-8")),
                json.loads(args.approvals.read_text(encoding="utf-8")),
            ).model_dump()
        else:
            result = research_pack()
        serialized = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
        output = getattr(args, "output", None)
        if output:
            with output.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(serialized)
        else:
            print(serialized, end="")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Resource preparation failed: {error}\n")


if __name__ == "__main__":
    main()
