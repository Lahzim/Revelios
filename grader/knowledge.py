"""Curated research metadata and authored draft cards for educator release review.

These drafts contain no patient truth and confer no institutional approval.
Release documents explicitly bind their approved source IDs to these references.
"""

CATALOG_VERSION = "2026-11-28.1"

SOURCES = {
    "calgary_cambridge": {
        "title": "Calgary–Cambridge Guide to the Medical Interview",
        "url": "https://cumming.ucalgary.ca/sites/default/files/teams/6/learners%20in%20difficulty/Resources%20for%20PD/The%20Calgary-Cambridge%20Guide%20to%20the%20Medical%20Interview.pdf",
        "locator": "Initiating the session; gathering information, items 12–15; closing the session",
        "kind": "communication",
        "version": "Undated hosted edition, accessed 2026-11-28",
        "rights": "Copyright retained by original owners. Record permission before redistribution or training.",
    },
    "harvard_objectives": {
        "title": "Harvard Medical School MD Program Objectives",
        "url": "https://medstudenthandbook.hms.harvard.edu/md-program-objectives",
        "locator": "Patient Care, objective 2; Interpersonal and Communication Skills, objectives 1–3",
        "kind": "curriculum",
        "version": "Page updated 2024-08-01, accessed 2026-11-28",
        "rights": "Link and paraphrase. Training or republication requires a separate rights review.",
    },
    "yedidia_2003": {
        "title": "Effect of Communications Training on Medical Student Performance",
        "url": "https://jamanetwork.com/journals/jama/fullarticle/197213",
        "locator": "Abstract; Methods, Measures; doi:10.1001/jama.290.9.1157",
        "kind": "instrument",
        "version": "JAMA 2003;290(9):1157–1165",
        "rights": "Publisher copyright. Link and paraphrase only pending permission.",
    },
    "memo": {
        "title": "MeMo: Memory as a Model",
        "url": "https://arxiv.org/html/2605.15156v2",
        "locator": "Sections 4.1, 4.2, 4.4, 5 and limitations",
        "kind": "architecture",
        "version": "arXiv:2605.15156v2",
        "rights": "CC BY 4.0 as stated on article. Preserve attribution.",
    },
}

# Original draft anchors informed by the located material, awaiting local calibration.
DRAFT_CARDS = {
    "opening": {
        "source_id": "calgary_cambridge", "scope": "Opening and agenda",
        "observable": "Invite the patient's agenda.",
        "anchors": ["No invitation", "Narrow invitation", "Open invitation with room to respond"],
        "abstain_when": "The opening is missing or unreliable.",
    },
    "clarification": {
        "source_id": "calgary_cambridge", "scope": "Gathering information",
        "observable": "Clarify an unclear statement.",
        "anchors": ["Unclear statement ignored", "Clarification attempted", "Meaning checked with the patient"],
        "abstain_when": "The cue or response is unreliable.",
    },
    "synthesis": {
        "source_id": "calgary_cambridge", "scope": "Synthesis and closure",
        "observable": "Summarize established information and invite correction.",
        "anchors": ["No synthesis", "Accurate summary", "Accurate summary with correction invited"],
        "abstain_when": "Established information or closure is missing.",
    },
    "relevant_history": {
        "source_id": "harvard_objectives", "scope": "Station-specific history",
        "observable": "Explore the history elements selected by the station author.",
        "anchors": ["No specified history explored", "Some specified elements explored", "All required elements explored"],
        "abstain_when": "Required case elements or disclosures are unavailable.",
        "medical_content": "TODO(medical): P2 and the educator must supply station-specific history and observable anchors.",
    },
    "patient_perspective": {
        "source_id": "harvard_objectives", "scope": "Patient perspective",
        "observable": "Respond to the concerns actually expressed.",
        "anchors": ["Expressed concern ignored", "Concern acknowledged", "Concern acknowledged and explored"],
        "abstain_when": "A concern cannot be reliably established.",
    },
}


def research_pack() -> dict:
    """Export a draft review artifact. It deliberately has no release approval fields."""
    return {"version": CATALOG_VERSION, "status": "draft_for_educator_review",
            "sources": SOURCES, "criteria": DRAFT_CARDS}


if __name__ == "__main__":
    import json

    print(json.dumps(research_pack(), indent=2, ensure_ascii=False))
