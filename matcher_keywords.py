"""
Keyword-based matcher. Stage 1 (see main.py) always uses this directly --
cheap, title-only, runs across every candidate on every site. Stage 2 goes
through matcher.py instead, which tries the LLM (matcher_llm.py) first and
falls back to this module when the LLM can't be used for that call.

Relevance is deliberately broad: ANY job located in Israel counts,
regardless of role/profession -- not just technical roles. role/level/
location are still scored (for the informational score% shown in the
tracker), but only senior_conflict and foreign_conflict actually gate
compatibility now. Neither role nor role_non_software disqualifies
anything anymore -- a hardware engineer role or a job in Haifa is just as
"compatible" as a junior backend role in Tel Aviv, as long as it's not
explicitly foreign and not explicitly senior/management.

A posting that names a non-Israel location (and no Israeli one) is an
outright disqualifier ("foreign_conflict") -- missing location info is
treated as "unknown, don't penalize" (most scraped titles don't mention
location at all, since the site itself is already Israel-specific), but
an explicit foreign location is a real conflict, not just an absence of a
positive signal. Likewise an explicit senior/management signal
("senior_conflict") is an outright disqualifier regardless of everything
else -- the candidate is still a 0-2 year junior, even though the role
itself is now unconstrained.

A job is "compatible" if there's no senior_conflict and no foreign_conflict.
Score is purely informational now, not a gate.
"""

from config import KEYWORDS, WEIGHTS


def _matches(text: str, keywords: list[str]) -> bool:
    text = text.lower()
    return any(kw.lower() in text for kw in keywords)


def score_job_keywords(title: str, extra_text: str = "") -> dict:
    """
    title: the link text / job title we scraped
    extra_text: optional extra context (e.g. surrounding snippet), improves
                recall for location/level info that isn't in the title itself
    Returns {"score": int, "compatible": bool, "matched": [categories],
              "senior_conflict": bool, "foreign_conflict": bool}
    """
    combined = f"{title} {extra_text}"
    matched = []
    score = 0

    # "role" alone (developer/programmer/backend/...) is unambiguous. Bare
    # "engineer" (English) or "מפתח"/"מהנדס" (Hebrew) is not -- those are used
    # just as often for hardware/mechanical/systems roles, so they only count
    # toward role when paired with a software-context qualifier word.
    role_match = _matches(combined, KEYWORDS["role"]) or (
        _matches(combined, KEYWORDS["role_ambiguous"])
        and _matches(combined, KEYWORDS["role_software_qualifier"])
    )
    if role_match:
        matched.append("role")
        score += WEIGHTS["role"]

    if _matches(combined, KEYWORDS["location"]):
        matched.append("location")
        score += WEIGHTS["location"]

    senior_conflict = _matches(combined, KEYWORDS["level_senior"])
    if not senior_conflict and _matches(combined, KEYWORDS["level_junior"]):
        matched.append("level")
        score += WEIGHTS["level"]

    # Only a disqualifier when there's no actual Israeli place name also
    # mentioned -- trust the positive signal over the negative one if both
    # are present. Deliberately checks location_israel_named rather than
    # "location" in matched: bare "remote" doesn't say remote-from-WHERE,
    # so "US, CA, Remote" must not clear this the way "Tel Aviv" would.
    foreign_conflict = (
        not _matches(combined, KEYWORDS["location_israel_named"])
        and _matches(combined, KEYWORDS["location_foreign"])
    )

    # "Any job in Israel" is now in scope, so a non-center city (Haifa,
    # Beer Sheva, Jerusalem, ...) is no longer a disqualifier -- kept in the
    # return shape (always False) since main.py/test_relevant_jobs_audit.py
    # still reference this key.
    periphery_conflict = False

    # Informational only now (not a gate) -- still useful to know a title
    # matched a hardware/mechanical/electrical discipline rather than
    # software, even though it no longer disqualifies the job.
    non_software_conflict = _matches(combined, KEYWORDS["role_non_software"])

    compatible = not senior_conflict and not foreign_conflict

    return {
        "score": score,
        "compatible": compatible,
        "matched": matched,
        "senior_conflict": senior_conflict,
        "foreign_conflict": foreign_conflict,
        "periphery_conflict": periphery_conflict,
        "non_software_conflict": non_software_conflict,
    }
