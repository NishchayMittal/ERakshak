import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.compiler import generate_case_graph
from app.database import Base
from app.models import Case, Finding, Identifier, IdentifierType, Investigator


def _make_memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_generate_case_graph_missing_case_raises_404():
    db = _make_memory_db()
    with pytest.raises(HTTPException) as exc:
        generate_case_graph("nonexistent-case", db, "inv-1")
    assert exc.value.status_code == 404
    db.close()


def test_generate_case_graph_assembles_nodes_and_edges():
    db = _make_memory_db()
    inv = Investigator(id="inv-1", badge_id="INV-100", full_name="Tester", hashed_password="x", is_approved=True)
    case = Case(id="case-1", title="Graph Test", lead_investigator_id="inv-1")
    ident = Identifier(
        id="id-1", type=IdentifierType.domain, raw_value="evil.example",
        normalized_value="evil.example", case_id="case-1", investigator_id="inv-1"
    )
    finding = Finding(
        identifier_id="id-1", connector_name="crtsh", result_type="subdomain",
        result_value="login.evil.example", confidence=0.95
    )
    db.add_all([inv, case, ident, finding])
    db.commit()

    graph = generate_case_graph("case-1", db, "inv-1")
    node_ids = {n["id"] for n in graph["nodes"]}
    assert "evil.example" in node_ids
    assert "login.evil.example" in node_ids
    assert len(graph["edges"]) == 1
    assert graph["edges"][0]["sourceProvenance"] == "crt.sh"
    db.close()


def test_generate_case_graph_flags_pivot_node_with_three_or_more_edges():
    db = _make_memory_db()
    inv = Investigator(id="inv-1", badge_id="INV-100", full_name="Tester", hashed_password="x", is_approved=True)
    case = Case(id="case-1", title="Pivot Test", lead_investigator_id="inv-1")
    ident = Identifier(
        id="id-1", type=IdentifierType.username, raw_value="hub_user",
        normalized_value="hub_user", case_id="case-1", investigator_id="inv-1"
    )
    findings = [
        Finding(identifier_id="id-1", connector_name="username_enumeration", result_type="social_profile", result_value=f"https://site{i}.com/hub_user", confidence=0.9)
        for i in range(3)
    ]
    db.add_all([inv, case, ident, *findings])
    db.commit()

    graph = generate_case_graph("case-1", db, "inv-1")
    hub = next(n for n in graph["nodes"] if n["id"] == "hub_user")
    assert hub["pivot"] is True
    assert hub["expand_investigation"] is True
    db.close()
