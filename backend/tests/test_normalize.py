import pytest
from app.models import IdentifierType
from app.normalize import detect_type, normalize


def test_detect_type_core_identifiers():
    assert detect_type("Alice.Smith@Example.COM") == IdentifierType.email
    assert detect_type("192.168.1.10") == IdentifierType.ip
    assert detect_type("+91 98765 43210") == IdentifierType.phone
    assert detect_type("0x742d35Cc6634C0532925a3b844Bc454e4438f44e") == IdentifierType.wallet
    assert detect_type("example.org") == IdentifierType.domain
    assert detect_type("@john_doe") == IdentifierType.username
    assert detect_type("evidence/suspect.png") == IdentifierType.photo


def test_detect_type_names_and_other():
    assert detect_type("Neel Mhaske") == IdentifierType.name
    assert detect_type("Amitabh") == IdentifierType.name
    assert detect_type("?!") == IdentifierType.other


def test_normalize_email_username_domain_phone():
    assert normalize("  Alice@EXAMPLE.com ", IdentifierType.email) == "alice@example.com"
    assert normalize("Example.ORG ", IdentifierType.domain) == "example.org"
    assert normalize(" @John_Doe ", IdentifierType.username) == "john_doe"
    assert normalize("+91 (987) 654-3210", IdentifierType.phone) == "+919876543210"


def test_normalize_photo_and_indic_transliteration():
    assert normalize(r"\uploads\abc\photo.jpg/", IdentifierType.photo) == "uploads/abc/photo.jpg"
    # Devanagari transliteration to lowercase Latin
    assert normalize("नील", IdentifierType.name) == "nil"
