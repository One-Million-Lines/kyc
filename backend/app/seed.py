"""Seed a demo organization, owner user and verification flow."""
from .database import Base, SessionLocal, engine
from . import models
from .security import hash_password


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(models.User).filter_by(email="demo@example.com").first()
        if existing:
            print("Seed already present: demo@example.com / demo1234")
            return
        org = models.Organization(name="Demo Co", slug="demo-co")
        db.add(org); db.flush()
        user = models.User(
            organization_id=org.id,
            email="demo@example.com",
            password_hash=hash_password("demo1234"),
            full_name="Demo Owner",
            role="owner",
        )
        flow = models.VerificationFlow(
            organization_id=org.id,
            name="Default verification",
            description="Default flow for the demo organization.",
            required_document_types=["passport", "id_card", "driver_license"],
        )
        db.add(user); db.add(flow); db.commit()
        print("Seeded demo:")
        print("  email:    demo@example.com")
        print("  password: demo1234")
    finally:
        db.close()


if __name__ == "__main__":
    main()
