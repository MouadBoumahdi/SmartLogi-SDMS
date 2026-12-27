"""FastAPI dependencies for authentication (JWT) and role checks (RBAC)."""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.repository import UtilisateurRepository
from app.auth.service import AuthService
from app.core.database import get_db
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_access_token
from app.livreurs.repository import LivreurRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def get_auth_service(db: Session = Depends(get_db)) -> AuthService:
    """Build the AuthService with its repositories."""
    return AuthService(UtilisateurRepository(db), LivreurRepository(db))


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    service: AuthService = Depends(get_auth_service),
) -> Utilisateur:
    """Return the logged-in user from the Bearer token, or raise 401."""
    if token is None:
        raise UnauthorizedException("Authentification requise.")
    payload = decode_access_token(token)
    return service.get_active_user(int(payload["sub"]))


def require_roles(*roles: RoleUtilisateur) -> Callable[..., Utilisateur]:
    """Create a dependency that allows only the given roles, or raises 403."""

    def check_role(
        utilisateur: Utilisateur = Depends(get_current_user),
    ) -> Utilisateur:
        if utilisateur.role not in roles:
            raise ForbiddenException(
                "Vous n'avez pas les droits pour cette action."
            )
        return utilisateur

    return check_role


# Ready-made role checks, used in the routers.
GESTIONNAIRE_ONLY = require_roles(RoleUtilisateur.GESTIONNAIRE)
ALL_ROLES = require_roles(*RoleUtilisateur)