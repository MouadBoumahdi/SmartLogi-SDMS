"""Authentication routes: register, login and current user."""

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth.dependencies import get_auth_service, get_current_user
from app.auth.models import Utilisateur
from app.auth.schemas import RegisterRequest, TokenResponse, UtilisateurResponse
from app.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentification"])


@router.post(
    "/register",
    response_model=UtilisateurResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    data: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
):
    """Inscription d'un client expéditeur (crée son profil et son compte)."""
    return service.register(data)


@router.post("/login", response_model=TokenResponse)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(get_auth_service),
):
    """Connexion : le champ username contient l'email. Renvoie un access token JWT."""
    return service.login(form.username, form.password)


@router.get("/me", response_model=UtilisateurResponse)
def me(
    utilisateur: Utilisateur = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
):
    """Informations du compte connecté."""
    return service.me(utilisateur)