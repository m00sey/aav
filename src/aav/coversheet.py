"""AAV cover sheet — the structured `a`-block metadata for an AAV dossier.

Models the GLEIF AAV checklist (v2.5): the submission's identity, the submitter
and authorized-representative contacts, the additional yes/no confirmations, the
attestation statement, and the per-component checklist status. The actual
evidence (document digests) lives in the dossier's `e` edges, not here.

`demo_cover_sheet` builds a realistic cover sheet for the PoC, mapping wrapped
sample documents to their checklist components.
"""

from __future__ import annotations

# AAV checklist v2.5 component catalogue (id -> name).
COMPONENTS = {
    "1": "LOU Annual Accreditation Verification Questionnaire",
    "2": "Supporting Documentation for Annual Verification Questionnaire",
    "3": "Cost Recovery Compliance Report (Actuals/Estimates)",
    "4": "Cost Recovery Third Party Opinion",
    "5": "LEI Issuance and Renewal Estimates",
    "6": "Most Recent Annual Report / Audited or Unaudited Financial Statements and/or Operating Budget",
    "7": "Most Recent Business Registry Documentation",
    "8": "LEI Sample Document",
    "8a": "Data Quality Questions",
    "8b": "LEI-CDF",
    "8c": "Challenges Summary",
    "8d": "Missing RAEID",
    "8e": "Duplicate LEIs",
    "8f": "Dropped LEIs",
    "8g": "LEI Reference Data Modifications",
    "8h": "Supporting Documentation",
    "8i": "High-Risk Jurisdictions",
    "8j": "Transfers",
    "8k": "Pre-check",
    "9": "Most Recent Organization Chart and Finance Department Chart",
    "10": "Current end-user Customer Agreement (Terms & Conditions / Appendix 5)",
    "11": "Registration Agent Portfolio",
    "12": "Lapsed LEI - LOU Best Practices",
}

# AAV checklist id -> dossier edge name. A short, human approximation of each
# line item, used as the `e` edge key so the dossier reads semantically. Edge
# names are free-form in the dossier spec; the verifier reserves only `d` and
# `authority` and resolves all other edges by SAID, so these are safe to choose.
COMPONENT_SLUGS = {
    "1": "questionnaire",
    "2": "questionnaire_support",
    "3": "cost_recovery_report",
    "4": "cost_recovery_opinion",
    "5": "lei_estimates",
    "6": "financials",
    "7": "registry_docs",
    "8": "lei_sample",
    "8a": "lei_data_quality",
    "8b": "lei_cdf",
    "8c": "lei_challenges",
    "8d": "lei_missing_raeid",
    "8e": "lei_duplicates",
    "8f": "lei_dropped",
    "8g": "lei_refdata_mods",
    "8h": "lei_sample_support",
    "8i": "lei_high_risk_juris",
    "8j": "lei_transfers",
    "8k": "lei_precheck",
    "9": "org_chart",
    "10": "customer_agreement",
    "11": "registration_agent_portfolio",
    "12": "lapsed_lei_practices",
}

ATTESTATION = (
    "I confirm that I am a duly authorized representative of my organization with "
    "sufficient authority to submit documentation materials to the annual "
    "verification accreditation process and provide the information presented in "
    "this submission."
)

# Keyword -> component id, for mapping a filename to its checklist item.
_KEYWORDS = [
    ("questionnaire", "1"),
    ("cost-recovery", "3"),
    ("estimate", "5"),
    ("financ", "6"),
    ("annual-report", "6"),
    ("registry", "7"),
    ("lei-sample", "8"),
    ("org-chart", "9"),
    ("organization", "9"),
    ("customer", "10"),
    ("agreement", "10"),
    ("registration-agent", "11"),
    ("lapsed", "12"),
    ("checklist", "2"),
]


def component_for(filename: str) -> str | None:
    low = filename.lower()
    return next((cid for kw, cid in _KEYWORDS if kw in low), None)


def edge_name_for(cid: str) -> str:
    """The dossier ``e`` edge key for a checklist component — a line-item slug
    (see :data:`COMPONENT_SLUGS`), or the id itself for an off-catalogue id."""
    return COMPONENT_SLUGS.get(cid, cid)


def assign_components(filenames) -> list[tuple[str, str]]:
    """Map each filename (in order) to ``(checklist_id, edge_name)``.

    The edge name is the component's line-item slug so the dossier's ``e`` edges
    read semantically (``questionnaire``, ``financials``, …) and line up 1:1 with
    the checklist component each evidences. Dedups so two files never claim the
    same component id (the collider falls back to ``doc<i>``). Used by both the
    cover sheet (to set each component's ``artifact`` reference) and dossier
    assembly (to name the edges), keeping the two in lockstep.
    """
    out: list[tuple[str, str]] = []
    used: set[str] = set()
    for i, fn in enumerate(filenames):
        cid = component_for(fn)
        if cid is None or cid in used:
            cid = f"doc{i}"
        used.add(cid)
        out.append((cid, edge_name_for(cid)))
    return out


def demo_cover_sheet(filenames, *, lou="Example Local Operating Unit Ltd.",
                     lei="STUB-LEI-0001", reporting_period="2025",
                     ref="AAV-POC-001") -> dict:
    """Build a realistic AAV cover sheet for the wrapped ``filenames`` (in order).

    Emits the **full** v2.5 checklist: each provided document is an ``uploaded``
    entry referencing its line-item edge (e.g. ``questionnaire``), and every other catalogue
    component is addressed with a status (``not_applicable``, plus one
    ``to_be_provided`` for realism) — so the cover sheet describes every AAV
    component, not just the provided ones. Returns the `a`-block metadata
    (without ``d``/``dt``, which issuance adds).
    """
    checklist: dict = {}
    for (cid, edge), fn in zip(assign_components(filenames), filenames):
        checklist[cid] = {"name": COMPONENTS.get(cid, fn), "status": "uploaded",
                          "files": [fn], "artifact": edge}
    # Address every remaining catalogue component so the AAV is fully described.
    for cid, name in COMPONENTS.items():
        checklist.setdefault(cid, {"name": name, "status": "not_applicable"})
    # One realistic "coming later" component, if it wasn't provided.
    if checklist["12"]["status"] == "not_applicable":
        checklist["12"] = {"name": COMPONENTS["12"], "status": "to_be_provided",
                           "dueDate": "2026-09-30"}

    return {
        "lou": lou,
        "LEI": lei,
        "accreditationCertificateDate": "2020-01-01",
        "scope": "Local Operating Unit",
        "reportingPeriod": reporting_period,
        "ref": ref,
        "submitter": {"name": "Jane Submitter", "title": "Compliance Officer",
                      "email": "submitter@example.org", "telephone": "+1-555-0100"},
        "authorizedRepresentative": {"name": "Jane Signer",
                                     "title": "Authorized Representative",
                                     "email": "lar@example.org", "telephone": "+1-555-0101"},
        "attestation": {"statement": ATTESTATION, "confirmed": True},
        "additionalQuestions": {
            "costRecoveryPrinciple": True,
            "conflictOfInterestPolicy": True,
            "accreditationManualRead": True,
            "submissionCorrectCompleteCurrent": True,
            "dataPrivacyCompliance": True,
            "internalControlsL1L2": True,
            "endUserTermsMatchAppendix5": True,
        },
        "checklist": checklist,
    }
