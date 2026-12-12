# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-12 03:14 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 205
- **Trains annulés** : 2
- **Trains en retard ≥ 5 min ou annulés** : 18 (8.8 %)

- **Correspondances à St-Étienne Châteaucreux** : 304 analysées, **5 loupées** (1.6 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**8.8 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

| Percentile | Retard |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | à l'heure |
| 95 % | ≤ 5 min |
| 99 % | ≤ 30 min |

### Par ligne (fenêtre 24 h)

| Ligne | Trains | Annulés | % ≥ 5 min | P90 | P99 |
|---|---|---|---|---|---|
| C18 — Lyon ↔ St-Étienne | 98 | 1 | 12.2 % | 5 min | 20 min |
| P28 — St-Étienne ↔ Le Puy | 37 | 1 | 5.4 % | à l'heure | 63 min |
| C18+P28 (through-service) | 70 | 0 | 5.7 % | à l'heure | 16 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**1/18** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | NO_SERVICE | Défaillance de matériel - 889963  : Votre train ne circulera pas le 11 décembre. |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

62 trajets analysés (les deux sens fusionnés), dont 0 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**9.7 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | à l'heure |
| 90 % | à l'heure |
| 95 % | ≤ 29 min |
| 99 % | ≤ 30 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 6 | 701 | 84.1 % | 3.5 % | 2.0 % | 1842 |
| Mois en cours (décembre 2026) | 11 | 1320 | 89.6 % | 2.1 % | 1.3 % | 2237 |

_Jours exclus (collecte incomplète) : 2026-12-12._

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
