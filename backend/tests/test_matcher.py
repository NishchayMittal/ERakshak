from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Case, Finding, Identifier, IdentifierType, Investigator, LinkFeedback
from app.correlation.matcher import FellegiSunterModel, compute_correlations


def _make_memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_fellegi_sunter_known_match_vs_non_match():
    fs = FellegiSunterModel()
    match_vec = {
        "exact_match": 1,
        "name_match": 1,
        "username_match": 1,
        "email_username_match": 1,
        "shared_domains": 1,
        "shared_findings": 1,
    }
    non_match_vec = {
        "exact_match": 0,
        "name_match": 0,
        "username_match": 0,
        "email_username_match": 0,
        "shared_domains": 0,
        "shared_findings": 0,
    }
    p_match = fs.score_pair(match_vec)
    p_non_match = fs.score_pair(non_match_vec)

    assert p_match > 0.9
    assert p_non_match < 0.1


def test_fellegi_sunter_explanations_sorted_by_magnitude():
    fs = FellegiSunterModel()
    vec = {
        "exact_match": 1,
        "name_match": 1,
        "username_match": 0,
        "email_username_match": 1,
        "shared_domains": 0,
        "shared_findings": 0,
    }
    explanations = fs.get_explanations(vec)
    assert len(explanations) <= 3
    assert len(explanations) >= 1
    mags = [abs(e["value"]) for e in explanations]
    assert mags == sorted(mags, reverse=True)


def test_compute_correlations_links_email_and_matching_username():
    db = _make_memory_db()
    inv = Investigator(id="inv-1", badge_id="INV-100", full_name="Tester", hashed_password="x", is_approved=True)
    case = Case(id="case-1", title="Test Case", lead_investigator_id="inv-1")
    id1 = Identifier(
        id="id-1", type=IdentifierType.email, raw_value="jdoe99@gmail.com",
        normalized_value="jdoe99@gmail.com", case_id="case-1", investigator_id="inv-1"
    )
    id2 = Identifier(
        id="id-2", type=IdentifierType.username, raw_value="jdoe99",
        normalized_value="jdoe99", case_id="case-1", investigator_id="inv-1"
    )
    f1 = Finding(identifier_id="id-1", connector_name="hibp", result_type="breach", result_value="Adobe", confidence=0.9)
    f2 = Finding(identifier_id="id-2", connector_name="github", result_type="repo", result_value="Adobe", confidence=0.9)
    db.add_all([inv, case, id1, id2, f1, f2])
    db.commit()

    links = compute_correlations("case-1", db)
    assert len(links) == 1
    assert links[0]["relationType"] == "email_username_link"
    assert links[0]["confidence"] >= 0.5
    db.close()


def test_compute_correlations_respects_confirmed_and_rejected_feedback():
    db = _make_memory_db()
    inv = Investigator(id="inv-1", badge_id="INV-100", full_name="Tester", hashed_password="x", is_approved=True)
    case = Case(id="case-1", title="Test Case", lead_investigator_id="inv-1")
    id1 = Identifier(
        id="id-1", type=IdentifierType.name, raw_value="Alice",
        normalized_value="alice", case_id="case-1", investigator_id="inv-1"
    )
    id2 = Identifier(
        id="id-2", type=IdentifierType.domain, raw_value="unrelated.org",
        normalized_value="unrelated.org", case_id="case-1", investigator_id="inv-1"
    )
    fb = LinkFeedback(
        case_id="case-1", source_id="id-1", target_id="id-2",
        status="confirmed", investigator_id="inv-1"
    )
    db.add_all([inv, case, id1, id2, fb])
    db.commit()

    links = compute_correlations("case-1", db)
    assert len(links) == 1
    assert links[0]["relationType"] == "confirmed_match"
    assert links[0]["confidence"] == 1.0

    fb.status = "rejected"
    db.commit()
    assert compute_correlations("case-1", db) == []
    db.close()
