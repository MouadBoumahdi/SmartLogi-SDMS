import logging

from app.auth import mapper
from app.auth.models import RoleUtilisateur, Utilisateur
from app.auth.repository import UtilisateurRepository
from app.auth.schemas import (
    AccountCreate,
    LivreurAccountCreate,
    RegisterRequest,
    TokenResponse,
    UtilisateurResponse,
)
from app.clients import mapper as client_mapper
from app.core.exceptions import (
    BusinessRuleException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.livreurs.repository import LivreurRepository

logger = logging.getLogger(__name__)


class AuthService:
    """Business logic of authentication: accounts, login and current user."""

    def __init__(
        self, repository: UtilisateurRepository, livreur_repository: LivreurRepository
    ) -> None:
        self.repository = repository
        self.livreur_repository = livreur_repository

    def ensure_email_free(self, email: str) -> None:
        """Rule: one email = one account."""
        if self.repository.get_by_email(email) is not None:
            raise BusinessRuleException(f"L'email {email} est déjà utilisé.")

    def register(self, data: RegisterRequest) -> UtilisateurResponse:
        """Create a sender client profile and its account (role CLIENT_EXPEDITEUR)."""
        self.ensure_email_free(data.email)

        client = client_mapper.to_model(data)
        utilisateur = mapper.to_model(
            email=data.email,
            mot_de_passe_hash=hash_password(data.mot_de_passe),
            role=RoleUtilisateur.CLIENT_EXPEDITEUR,
        )
        utilisateur = self.repository.save_with_client(utilisateur, client)
        logger.info("Sender client account %s created", utilisateur.id)
        return mapper.to_response(utilisateur)

    def create_gestionnaire(self, data: AccountCreate) -> UtilisateurResponse:
        """Create a GESTIONNAIRE account (used by the command-line script only)."""
        self.ensure_email_free(data.email)
        utilisateur = mapper.to_model(
            email=data.email,
            mot_de_passe_hash=hash_password(data.mot_de_passe),
            role=RoleUtilisateur.GESTIONNAIRE,
        )
        utilisateur = self.repository.save(utilisateur)
        logger.info("Gestionnaire account %s created", utilisateur.id)
        return mapper.to_response(utilisateur)

    def create_livreur_account(self, data: LivreurAccountCreate) -> UtilisateurResponse:
        """Create the LIVREUR account of an existing driver profile (one account per driver)."""
        if self.livreur_repository.get_by_id(data.id_livreur) is None:
            raise NotFoundException("Livreur", data.id_livreur)
        if self.repository.get_by_livreur(data.id_livreur) is not None:
            raise BusinessRuleException(f"Le livreur {data.id_livreur} a déjà un compte.")
        self.ensure_email_free(data.email)

        utilisateur = mapper.to_model(
            email=data.email,
            mot_de_passe_hash=hash_password(data.mot_de_passe),
            role=RoleUtilisateur.LIVREUR,
            id_livreur=data.id_livreur,
        )
        utilisateur = self.repository.save(utilisateur)
        logger.info("Livreur account %s created for livreur %s", utilisateur.id, data.id_livreur)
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
