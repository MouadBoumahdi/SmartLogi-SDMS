"""Create a GESTIONNAIRE account from the command line (no public endpoint for this).

Usage:
    python -m app.scripts.create_gestionnaire --email admin@smartlogi.ma

The password is typed twice without being shown (getpass) and is never printed or logged.
"""

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.auth.repository import UtilisateurRepository
from app.auth.schemas import AccountCreate, UtilisateurResponse
from app.auth.service import AuthService
from app.core.database import SessionLocal
from app.core.exceptions import AppException
from app.livreurs.repository import LivreurRepository


def create_gestionnaire(
    email: str, mot_de_passe: str, session_factory: sessionmaker[Session] | None = None
) -> UtilisateurResponse:
    """Validate the data, then create the account through the AuthService."""
    data = AccountCreate(email=email, mot_de_passe=mot_de_passe)
    with (session_factory or SessionLocal)() as db:
        service = AuthService(UtilisateurRepository(db), LivreurRepository(db))
        return service.create_gestionnaire(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Créer un compte GESTIONNAIRE.")
    parser.add_argument("--email", required=True, help="Email du gestionnaire")
    args = parser.parse_args(argv)

    mot_de_passe = getpass.getpass("Mot de passe (8 caractères minimum) : ")
    if getpass.getpass("Confirmez le mot de passe : ") != mot_de_passe:
        print("Les deux mots de passe sont différents.")
        return 1

    try:
        compte = create_gestionnaire(args.email, mot_de_passe)
    except ValidationError as exc:
        print("Données invalides :", "; ".join(error["msg"] for error in exc.errors()))
        return 1
    except AppException as exc:
        print(exc.message)
        return 1

    print(f"Compte GESTIONNAIRE {compte.email} créé (id {compte.id}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
