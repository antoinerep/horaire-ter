# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-30 03:14 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 250
- **Trains annulés** : 1
- **Trains en retard ≥ 5 min ou annulés** : 28 (11.2 %)

- **Correspondances à St-Étienne Châteaucreux** : 384 analysées, **8 loupées** (2.1 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**11.2 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

| Percentile | Retard |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | ≤ 5 min |
| 95 % | ≤ 5 min |
| 99 % | ≤ 15 min |

### Par ligne (fenêtre 24 h)

| Ligne | Trains | Annulés | % ≥ 5 min | P90 | P99 |
|---|---|---|---|---|---|
| C18 — Lyon ↔ St-Étienne | 128 | 0 | 11.7 % | 5 min | 9 min |
| P28 — St-Étienne ↔ Le Puy | 42 | 0 | 21.4 % | 5 min | 13 min |
| C18+P28 (through-service) | 80 | 1 | 5.0 % | à l'heure | 24 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**1/28** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | REDUCED_SERVICE | Incident lors de la préparation du train: votre train a pour origine exceptionnelle Saint-Étienne . |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

78 trajets analysés (les deux sens fusionnés), dont 3 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**12.8 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | ≤ 5 min |
| 95 % | ≤ 5 min |
| 99 % | ≤ 49 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 6 | 577 | 89.8 % | 1.1 % | 1.2 % | 1180 |
| Mois en cours (décembre 2026) | 29 | 3172 | 89.9 % | 2.0 % | 1.0 % | 5241 |

_Jours exclus (collecte incomplète) : 2026-12-30._

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
