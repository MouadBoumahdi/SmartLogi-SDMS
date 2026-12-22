# Diagramme de classes UML — SDMS

Diagramme du modèle métier (tables principales du cahier des charges).
GitHub affiche ce diagramme automatiquement (syntaxe Mermaid).

```mermaid
classDiagram
    direction LR

    class ClientExpediteur {
        +int id
        +str nom
        +str prenom
        +str email
        +str telephone
        +str adresse
    }

    class Destinataire {
        +int id
        +str nom
        +str prenom
        +str email
        +str telephone
        +str adresse
    }

    class Zone {
        +int id
        +str nom
        +str code_postal
    }

    class Livreur {
        +int id
        +str nom
        +str prenom
        +str telephone
        +str vehicule
        +int id_zone
    }

    class Colis {
        +int id
        +str description
        +float poids
        +StatutColis statut
        +PrioriteColis priorite
        +str ville_destination
        +int id_livreur
        +int id_client_expediteur
        +int id_destinataire
        +int id_zone
        +datetime date_creation
        +str preuve_livraison
    }

    class HistoriqueLivraison {
        +int id
        +int id_colis
        +StatutColis statut
        +datetime date_changement
        +str commentaire
    }

    class StatutColis {
        <<enumeration>>
        cree
        collecte
        en_stock
        en_transit
        livre
    }

    class PrioriteColis {
        <<enumeration>>
        basse
        normale
        haute
    }

    ClientExpediteur "1" --> "0..*" Colis : envoie
    Destinataire "1" --> "0..*" Colis : reçoit
    Zone "1" --> "0..*" Colis : concerne
    Zone "1" --> "0..*" Livreur : couvre
    Livreur "0..1" --> "0..*" Colis : livre
    Colis "1" *-- "1..*" HistoriqueLivraison : historique
    Colis ..> StatutColis
    Colis ..> PrioriteColis
    HistoriqueLivraison ..> StatutColis

    note for Colis "id = numéro de suivi\nid_livreur et preuve_livraison peuvent être vides"
```

## Lecture du diagramme

| Relation | Signification |
|---|---|
| ClientExpediteur 1 → 0..* Colis | un client envoie zéro ou plusieurs colis |
| Destinataire 1 → 0..* Colis | un destinataire reçoit zéro ou plusieurs colis |
| Zone 1 → 0..* Livreur | un livreur appartient à une seule zone |
| Zone 1 → 0..* Colis | un colis est rattaché à une zone de livraison |
| Livreur 0..1 → 0..* Colis | un colis est affecté à au plus un livreur (aucun tant qu'il n'est pas affecté) |
| Colis 1 ◆ 1..* HistoriqueLivraison | **composition** : l'historique appartient au colis, il est créé avec lui (entrée « cree ») et supprimé avec lui |

## Règles métier portées par le modèle

1. **Historique automatique** : chaque création et chaque changement de statut ajoute une entrée `HistoriqueLivraison`.
2. **Preuve de livraison** : `preuve_livraison` est obligatoire pour passer au statut `livre`.
3. **Même zone** : un colis ne peut être affecté qu'à un livreur dont `id_zone` est égal à celui du colis.
4. **Cycle de vie strict** : `cree → collecte → en_stock → en_transit → livre`, une étape à la fois.
