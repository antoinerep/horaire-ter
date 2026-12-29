# Statistiques TER Lyon ↔ Le Puy

_Mis à jour le 2026-12-29 12:51 UTC — fenêtre des dernières 24 heures. TER Auvergne-Rhône-Alpes uniquement._

## Vue d'ensemble

- **Trains observés** : 185
- **Trains annulés** : 1
- **Trains en retard ≥ 5 min ou annulés** : 25 (13.5 %)

- **Correspondances à St-Étienne Châteaucreux** : 275 analysées, **3 loupées** (1.1 %). Médiane retard ressenti à St-Étienne : 0.0 min.

## Distribution des retards à l'arrivée

**Périmètre :** TER Auvergne-Rhône-Alpes sur l'axe Lyon ↔ Saint-Étienne ↔ Le Puy-en-Velay — trains qui passent par au moins 2 des 3 hubs (Lyon Part-Dieu/Perrache, Saint-Étienne Châteaucreux, Le Puy-en-Velay). Lignes C18 et P28 essentiellement. TGV, Intercités et trains hors-axe exclus. Annulations comptées au retard du prochain train de même direction. Hors correspondance (voir la section dédiée plus bas).

**13.5 % des trains arrivent avec au moins 5 min de retard** (fenêtre 24 h glissante).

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
| C18 — Lyon ↔ St-Étienne | 97 | 0 | 10.3 % | 2 min | 5 min |
| P28 — St-Étienne ↔ Le Puy | 30 | 0 | 36.7 % | 10 min | 14 min |
| C18+P28 (through-service) | 58 | 1 | 6.9 % | à l'heure | 34 min |

## Motifs de retard (fenêtre 24 h)

_Motifs remontés par l'API SNCF (`/disruptions`, puis flux SIRI SX depuis le 24/11/2026) pour les trains en retard ≥ 5 min ou annulés sur la fenêtre. Un motif = un train._

**1/25** trains perturbés associés à un motif.

| Trains | Effet | Motif |
|---|---|---|
| 1 | REDUCED_SERVICE | Incident lors de la préparation du train: votre train a pour origine exceptionnelle Saint-Étienne . |

## Focus Lyon ↔ Le Puy (correspondance Saint-Étienne incluse)

58 trajets analysés (les deux sens fusionnés), dont 1 avec correspondance loupée. Le retard est mesuré à la gare d'arrivée finale, en prenant le train de substitution si la correspondance à Saint-Étienne a été ratée.

**20.7 %** des trajets avec au moins 5 min de retard à l'arrivée.

| Percentile | Retard arrivée |
|---|---|
| 50 % | à l'heure |
| 80 % | ≤ 3 min |
| 90 % | ≤ 5 min |
| 95 % | ≤ 5 min |
| 99 % | ≤ 16 min |

## 7 derniers jours et mois en cours

_Jours à collecte complète uniquement. Régularité = trains arrivés avec moins de 5 min de retard / trains ayant circulé._

| Période | Jours | Trains | Régularité | ≥ 15 min | Supprimés | Minutes perdues |
|---|---|---|---|---|---|---|
| 7 derniers jours | 7 | 702 | 92.2 % | 1.3 % | 1.0 % | 1185 |
| Mois en cours (décembre 2026) | 29 | 3172 | 90.2 % | 2.0 % | 1.0 % | 5181 |

📅 **Historique** : [rapports mensuels et bilan annuel](reports/) · [tableau de bord](https://antoinerep.github.io/horaire-ter/).

📄 **Listes détaillées** (trains en retard + correspondances) : voir [DETAIL.md](DETAIL.md).
