import logging

from app.auth import mapper
from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.repository import UtilisateurRepository
from app.auth.schemas import RegisterRequest, TokenResponse, UtilisateurResponse
from app.clients import mapper as client_mapper
from app.core.exceptions import BusinessRuleException, ForbiddenException, UnauthorizedException
from app.core.security import create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)


class AuthService:
    """Business logic of authentication: register, login and current user."""

    def __init__(self, repository: UtilisateurRepository) -> None:
        self.repository = repository

    def register(self, data: RegisterRequest) -> UtilisateurResponse:
        """Create a sender client profile and its account (role CLIENT_EXPEDITEUR)."""
        if self.repository.get_by_email(data.email) is not None:
            raise BusinessRuleException(f"L'email {data.email} est déjà utilisé.")

        client = client_mapper.to_model(data)
        utilisateur = mapper.to_model(
            email=data.email,
            mot_de_passe_hash=hash_password(data.mot_de_passe),
            role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        )
        utilisateur = self.repository.save_with_client(utilisateur, client)
        logger.info("Sender client account %s created", utilisateur.id)
        return mapper.to_response(utilisateur)

    def login(self, email: str, mot_de_passe: str) -> TokenResponse:
        """Check the email and password, then return a JWT access token."""
        utilisateur = self.repository.get_by_email(email)
        if utilisateur is None or not verify_password(
            mot_de_passe, utilisateur.mot_de_passe_hash
        ):
            raise UnauthorizedException("Email ou mot de passe incorrect.")
        if not utilisateur.actif:
            raise ForbiddenException("Ce compte est désactivé.")

        token = create_access_token(utilisateur.id, utilisateur.role.value)
        logger.info("User %s logged in", utilisateur.id)
        return TokenResponse(access_token=token)

    def get_active_user(self, utilisateur_id: int) -> Utilisateur:
        """Return the account of a token, or 401 if it no longer exists or is disabled."""
        utilisateur = self.repository.get_by_id(utilisateur_id)
        if utilisateur is None or not utilisateur.actif:
            raise UnauthorizedException("Compte introuvable ou désactivé.")
        return utilisateur

    def me(self, utilisateur: Utilisateur) -> UtilisateurResponse:
        """Return the information of the connected user."""
        return mapper.to_response(utilisateur)