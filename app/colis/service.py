import logging

from app.auth.models import RoleUtilisateur, Utilisateur
from app.clients.repository import ClientRepository
from app.colis import mapper
from app.colis.models import Colis, HistoriqueLivraison, PrioriteColis, StatutColis
from app.colis.repository import ColisRepository
from app.colis.schemas import (
    AffectationRequest,
    ColisCreate,
    ColisResponse,
    ColisUpdate,
    HistoriqueResponse,
    StatutPublicResponse,
    StatutUpdate,
    SuiviResponse,
)
from app.core.exceptions import BusinessRuleException, ForbiddenException, NotFoundException
from app.core.pagination import Page, PaginationParams
from app.destinataires.repository import DestinataireRepository
from app.livreurs.models import Livreur
from app.livreurs.repository import LivreurRepository
from app.zones.repository import ZoneRepository

logger = logging.getLogger(__name__)

# The mandatory order of the statuses: cree -> collecte -> en_stock -> en_transit -> livre
ORDRE_STATUTS = list(StatutColis)


class ColisService:
    """Business logic for parcels: lifecycle, assignment and history."""

    def __init__(
        self,
        repository: ColisRepository,
        client_repository: ClientRepository,
        destinataire_repository: DestinataireRepository,
        zone_repository: ZoneRepository,
        livreur_repository: LivreurRepository,
    ) -> None:
        self.repository = repository
        self.client_repository = client_repository
        self.destinataire_repository = destinataire_repository
        self.zone_repository = zone_repository
        self.livreur_repository = livreur_repository

    # ---------- checks ----------

    def get_colis_or_404(self, colis_id: int) -> Colis:
        """Return the parcel, or raise a 404 error if it does not exist."""
        colis = self.repository.get_by_id(colis_id)
        if colis is None:
            raise NotFoundException("Colis", colis_id)
        return colis

    def get_livreur_or_404(self, livreur_id: int) -> Livreur:
        """Return the driver, or raise a 404 error if it does not exist."""
        livreur = self.livreur_repository.get_by_id(livreur_id)
        if livreur is None:
            raise NotFoundException("Livreur", livreur_id)
        return livreur

    def ensure_client_exists(self, client_id: int) -> None:
        if self.client_repository.get_by_id(client_id) is None:
            raise NotFoundException("Client expéditeur", client_id)

    def ensure_destinataire_exists(self, destinataire_id: int) -> None:
        if self.destinataire_repository.get_by_id(destinataire_id) is None:
            raise NotFoundException("Destinataire", destinataire_id)

    def ensure_zone_exists(self, zone_id: int) -> None:
        if self.zone_repository.get_by_id(zone_id) is None:
            raise NotFoundException("Zone", zone_id)

    @staticmethod
    def ensure_can_access(colis: Colis, utilisateur: Utilisateur) -> None:
        """Rule (ownership): a client sees only his parcels, a driver only his assigned ones."""
        if (
            utilisateur.role == RoleUtilisateur.CLIENT_EXPEDITEUR
            and colis.id_client_expediteur != utilisateur.id_client_expediteur
        ):
            raise ForbiddenException(f"Le colis {colis.id} ne vous appartient pas.")
        if (
            utilisateur.role == RoleUtilisateur.LIVREUR
            and colis.id_livreur != utilisateur.id_livreur
        ):
            raise ForbiddenException(f"Le colis {colis.id} ne vous est pas assigné.")

    @staticmethod
    def ownership_filters(utilisateur: Utilisateur) -> dict[str, int | None]:
        """Filters that limit a list to the parcels the user is allowed to see."""
        if utilisateur.role == RoleUtilisateur.CLIENT_EXPEDITEUR:
            return {"id_client_expediteur": utilisateur.id_client_expediteur}
        if utilisateur.role == RoleUtilisateur.LIVREUR:
            return {"id_livreur": utilisateur.id_livreur}
        return {}

    @staticmethod
    def add_historique(colis: Colis, statut: StatutColis, commentaire: str | None) -> None:
        """Rule: every creation and status change adds an entry to the history."""
        colis.historique.append(HistoriqueLivraison(statut=statut, commentaire=commentaire))

    # ---------- CRUD ----------

    def create(self, utilisateur: Utilisateur, data: ColisCreate) -> ColisResponse:
        """Create a delivery request (status 'cree') and its first history entry."""
        # Rule (ownership): a client creates parcels only in his own name.
        if (
            utilisateur.role == RoleUtilisateur.CLIENT_EXPEDITEUR
            and data.id_client_expediteur != utilisateur.id_client_expediteur
        ):
            raise ForbiddenException("Vous ne pouvez créer des colis qu'à votre nom.")
        self.ensure_client_exists(data.id_client_expediteur)
        self.ensure_destinataire_exists(data.id_destinataire)
        self.ensure_zone_exists(data.id_zone)

        colis = mapper.to_model(data)
        colis.statut = StatutColis.CREE
        self.add_historique(colis, StatutColis.CREE, "Colis créé")
        colis = self.repository.save(colis)
        logger.info("Colis %s created", colis.id)
        return mapper.to_response(colis)

    def get(self, utilisateur: Utilisateur, colis_id: int) -> ColisResponse:
        """Return one parcel (if the user is allowed to see it)."""
        colis = self.get_colis_or_404(colis_id)
        self.ensure_can_access(colis, utilisateur)
        return mapper.to_response(colis)

    def list_page(
        self,
        utilisateur: Utilisateur,
        params: PaginationParams,
        statut: StatutColis | None = None,
        id_zone: int | None = None,
        ville: str | None = None,
        priorite: PrioriteColis | None = None,
        search: str | None = None,
        sort_by: str = "date_creation",
        order: str = "desc",
    ) -> Page[ColisResponse]:
        """Return one page of the parcels the user may see (filters, search, sorting)."""
        colis, total = self.repository.list_page(
            params.offset,
            params.size,
            statut=statut,
            id_zone=id_zone,
            ville=ville,
            priorite=priorite,
            search=search,
            sort_by=sort_by,
            order=order,
            **self.ownership_filters(utilisateur),
        )
        return Page.create([mapper.to_response(c) for c in colis], total, params)

    def update(self, colis_id: int, data: ColisUpdate) -> ColisResponse:
        """Modify a parcel's information (only the fields sent)."""
        colis = self.get_colis_or_404(colis_id)
        if data.id_destinataire is not None:
            self.ensure_destinataire_exists(data.id_destinataire)
        if data.id_zone is not None:
            self.ensure_zone_exists(data.id_zone)
            # Rule: the assigned driver must belong to the parcel's zone.
            if colis.id_livreur is not None:
                livreur = self.get_livreur_or_404(colis.id_livreur)
                if livreur.id_zone != data.id_zone:
                    raise BusinessRuleException(
                        f"Le livreur {livreur.id} affecté au colis n'appartient pas "
                        f"à la zone {data.id_zone}."
                    )
        colis = mapper.apply_update(colis, data)
        colis = self.repository.save(colis)
        logger.info("Colis %s updated", colis.id)
        return mapper.to_response(colis)

    def delete(self, colis_id: int) -> None:
        """Delete a parcel and its history."""
        colis = self.get_colis_or_404(colis_id)
        self.repository.delete(colis)
        logger.info("Colis %s deleted", colis_id)

    # ---------- business actions ----------

    def affecter(self, colis_id: int, data: AffectationRequest) -> ColisResponse:
        """Assign a parcel to a driver of the same zone."""
        colis = self.get_colis_or_404(colis_id)
        livreur = self.get_livreur_or_404(data.id_livreur)
        if colis.statut == StatutColis.LIVRE:
            raise BusinessRuleException(f"Le colis {colis.id} est déjà livré.")
        # Rule: a parcel must be assigned to a driver of its zone.
        if livreur.id_zone != colis.id_zone:
            raise BusinessRuleException(
                f"Le livreur {livreur.id} (zone {livreur.id_zone}) n'appartient pas "
                f"à la zone du colis (zone {colis.id_zone})."
            )
        colis.id_livreur = livreur.id
        colis = self.repository.save(colis)
        logger.info("Colis %s assigned to livreur %s", colis.id, livreur.id)
        return mapper.to_response(colis)

    def changer_statut(
        self, utilisateur: Utilisateur, colis_id: int, data: StatutUpdate
    ) -> ColisResponse:
        """Move a parcel to its next status and record it in the history."""
        colis = self.get_colis_or_404(colis_id)
        # Rule (ownership): a driver changes only the status of his assigned parcels.
        self.ensure_can_access(colis, utilisateur)

        # Rule: strict order, one step at a time.
        position = ORDRE_STATUTS.index(colis.statut)
        if position == len(ORDRE_STATUTS) - 1:
            raise BusinessRuleException(f"Le colis {colis.id} est déjà livré.")
        attendu = ORDRE_STATUTS[position + 1]
        if data.statut != attendu:
            raise BusinessRuleException(
                f"Transition interdite : '{colis.statut.value}' -> '{data.statut.value}'. "
                f"Statut suivant attendu : '{attendu.value}'."
            )

        # Rule: a delivered parcel must have a proof of delivery.
        if data.statut == StatutColis.LIVRE:
            if not data.preuve_livraison:
                raise BusinessRuleException(
                    "Une preuve de livraison est obligatoire pour le statut 'livre'."
                )
            colis.preuve_livraison = data.preuve_livraison

        colis.statut = data.statut
        self.add_historique(colis, data.statut, data.commentaire)
        colis = self.repository.save(colis)
        logger.info("Colis %s status -> %s", colis.id, colis.statut.value)
        return mapper.to_response(colis)

    # ---------- history and tracking ----------

    def historique(self, utilisateur: Utilisateur, colis_id: int) -> list[HistoriqueResponse]:
        """Return the history of one parcel (oldest first)."""
        colis = self.get_colis_or_404(colis_id)
        self.ensure_can_access(colis, utilisateur)
        return [mapper.historique_to_response(entry) for entry in colis.historique]

    def historique_complet(self, params: PaginationParams) -> Page[HistoriqueResponse]:
        """Return one page of the full delivery history (most recent first)."""
        entries, total = self.repository.list_historique_page(params.offset, params.size)
        return Page.create([mapper.historique_to_response(e) for e in entries], total, params)

    def suivi(self, utilisateur: Utilisateur, numero_suivi: int) -> SuiviResponse:
        """Return a parcel's status and history from its tracking number."""
        colis = self.get_colis_or_404(numero_suivi)
        self.ensure_can_access(colis, utilisateur)
        return mapper.to_suivi(colis)

    def statut_public(self, numero_suivi: int) -> StatutPublicResponse:
        """Public tracking (no account): only the status, last update and destination city."""
        return mapper.to_statut_public(self.get_colis_or_404(numero_suivi))

    def colis_du_livreur(
        self,
        utilisateur: Utilisateur,
        livreur_id: int,
        params: PaginationParams,
        statut: StatutColis | None = None,
    ) -> Page[ColisResponse]:
        """Return the parcels assigned to a driver (highest priority first)."""
        if utilisateur.role == RoleUtilisateur.LIVREUR and livreur_id != utilisateur.id_livreur:
            raise ForbiddenException("Vous ne pouvez consulter que vos propres colis.")
        self.get_livreur_or_404(livreur_id)
        colis, total = self.repository.list_page(
            params.offset,
            params.size,
            statut=statut,
            id_livreur=livreur_id,
            sort_by="priorite",
            order="desc",
        )
        return Page.create([mapper.to_response(c) for c in colis], total, params)

    def colis_du_client(
        self,
        utilisateur: Utilisateur,
        client_id: int,
        params: PaginationParams,
        statut: StatutColis | None = None,
    ) -> Page[ColisResponse]:
        """Return the parcels sent by a client (most recent first)."""
        if (
            utilisateur.role == RoleUtilisateur.CLIENT_EXPEDITEUR
            and client_id != utilisateur.id_client_expediteur
        ):
            raise ForbiddenException("Vous ne pouvez consulter que vos propres colis.")
        self.ensure_client_exists(client_id)
        colis, total = self.repository.list_page(
            params.offset,
            params.size,
            statut=statut,
            id_client_expediteur=client_id,
        )
        return Page.create([mapper.to_response(c) for c in colis], total, params)
