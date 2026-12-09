# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-09 18:05 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 143
- **Trains annulés** : 7
- **Trains en retard ≥ 5 min ou annulés** : 42 (29.4 %)

- **Correspondances à St-Étienne Châteaucreux** : 195 analysées, **11 loupées** (5.6 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**29.4 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

| Percentile | Retard |
|---|---|
| 50 % | à l'heure |
| 80 % | ≤ 8 min |
| 90 % | ≤ 20 min |
| 95 % | ≤ 50 min |
| 99 % | ≤ 68 min |

### Par ligne (fenêtre 24 h)

| Ligne | Trains | Annulés | % ≥ 5 min | P90 | P99 |
|---|---|---|---|---|---|
| C18 — Lyon ↔ St-Étienne | 76 | 5 | 38.2 % | 32 min | 210 min |
| P28 — St-Étienne ↔ Le Puy | 24 | 0 | 20.8 % | 5 min | 9 min |
| C18+P28 (through-service) | 43 | 2 | 18.6 % | 19 min | 60 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**2/42** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | OTHER_EFFECT | Un train immobilisé sur la ligne nécessite de modifier l'itinéraire habituel de votre train. |
| 1 | NO_SERVICE | Défaillance de matériel - 886746  : Votre train ne circulera pas le 8 décembre. |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

41 trajets analysés (les deux sens fusionnés), dont 0 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**26.8 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | ≤ 5 min |
| 90 % | ≤ 10 min |
| 95 % | ≤ 20 min |
| 99 % | ≤ 44 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 7 | 770 | 87.3 % | 2.7 % | 1.9 % | 1755 |
| Mois en cours (décembre 2026) | 9 | 1066 | 90.8 % | 1.9 % | 1.4 % | 1760 |

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
