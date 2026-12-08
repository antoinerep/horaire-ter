# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-08 15:42 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 168
- **Trains annulés** : 3
- **Trains en retard ≥ 5 min ou annulés** : 13 (7.7 %)

- **Correspondances à St-Étienne Châteaucreux** : 241 analysées, **3 loupées** (1.2 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**7.7 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

| Percentile | Retard |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | à l'heure |
| 95 % | ≤ 8 min |
| 99 % | ≤ 30 min |

### Par ligne (fenêtre 24 h)

| Ligne | Trains | Annulés | % ≥ 5 min | P90 | P99 |
|---|---|---|---|---|---|
| C18 — Lyon ↔ St-Étienne | 90 | 3 | 8.9 % | à l'heure | 33 min |
| P28 — St-Étienne ↔ Le Puy | 28 | 0 | 10.7 % | 2 min | 10 min |
| C18+P28 (through-service) | 50 | 0 | 4.0 % | à l'heure | 5 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**3/13** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | NO_SERVICE | Saturation des voies en gare - 886710  : Votre train ne circulera pas le 8 décembre. |
| 1 | NO_SERVICE | Incident lors de la préparation du train - 886724  : Votre train ne circulera pas le 8 décembre. |
| 1 | NO_SERVICE | Incident lors de la préparation du train - 886817  : Votre train ne circulera pas le 8 décembre. |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

51 trajets analysés (les deux sens fusionnés), dont 0 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**2.0 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | à l'heure |
| 95 % | à l'heure |
| 99 % | ≤ 5 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 7 | 769 | 92.9 % | 0.9 % | 0.9 % | 815 |
| Mois en cours (décembre 2026) | 8 | 938 | 94.2 % | 0.8 % | 0.7 % | 815 |

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
