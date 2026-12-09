import os

# Ensure required Settings env vars exist for isolated/CI test runs without a .env file
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-secret-key-for-pytest-only")
