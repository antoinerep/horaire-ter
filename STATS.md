# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-10 03:14 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 254
- **Trains annulés** : 6
- **Trains en retard ≥ 5 min ou annulés** : 40 (15.7 %)

- **Correspondances à St-Étienne Châteaucreux** : 383 analysées, **14 loupées** (3.7 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**15.7 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

| Percentile | Retard |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | ≤ 9 min |
| 95 % | ≤ 20 min |
| 99 % | ≤ 60 min |

### Par ligne (fenêtre 24 h)

| Ligne | Trains | Annulés | % ≥ 5 min | P90 | P99 |
|---|---|---|---|---|---|
| C18 — Lyon ↔ St-Étienne | 132 | 4 | 20.5 % | 10 min | 63 min |
| P28 — St-Étienne ↔ Le Puy | 42 | 0 | 11.9 % | 4 min | 8 min |
| C18+P28 (through-service) | 80 | 2 | 10.0 % | 2 min | 60 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**1/40** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | OTHER_EFFECT | Un train immobilisé sur la ligne nécessite de modifier l'itinéraire habituel de votre train. |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

77 trajets analysés (les deux sens fusionnés), dont 1 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**16.9 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | ≤ 5 min |
| 95 % | ≤ 20 min |
| 99 % | ≤ 52 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 6 | 643 | 85.1 % | 3.4 % | 2.3 % | 1735 |
| Mois en cours (décembre 2026) | 9 | 1066 | 90.3 % | 2.0 % | 1.4 % | 1795 |

_Jours exclus (collecte incomplète) : 2026-12-10._

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
