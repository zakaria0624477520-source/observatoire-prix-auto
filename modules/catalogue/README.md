# Estimation du prix catalogue au Maroc

Le jeu `tarifs_catalogue.csv` contient des références par version et des caractéristiques nécessaires à l’estimation. Chaque ligne donne la source, la nature du prix, la date de consultation et, lorsque le document l’indique, sa période tarifaire. L’empreinte SHA-256 identifie la capture utilisée pour extraire les champs. Un millésime véhicule et une date de consultation ont des significations distinctes.

## Sources et sélection

| Source | Montant relevé | Traitement |
|---|---|---|
| [Barème Dacia PGR](https://umtrte.com/resources/view/18/) et [barème Renault PGR](https://umtrte.com/resources/view/13/) | Colonne Prix Public TTC avant remise PGR, novembre 2026 | Une ligne par version, hors variantes avec packs, utilitaires VAN et motorisations ambiguës. La date de la capture reste séparée de celle du tarif. |
| [Configurateur Porsche Maroc](https://www.porsche.com/middle-east/fr/_morocco_/models/) | Prix client conseillé de base en MAD | Extraction des cartes de version comprenant un prix conseillé, la puissance, l’énergie et un lien de version. La fiche ne précise pas systématiquement le détail des taxes et frais. |
| Brochures Volkswagen et Kia référencées dans `tarifs_brochures.csv` | Ligne du prix public TTC | Transcription des références vérifiées. Les brochures anciennes et les marques représentées par une seule famille dans les références récentes restent consultables. |

Le document Dacia affiche la grille avant remise et les remises dans des colonnes distinctes. Le mois est celui de ce barème archivé avec l’édition Renault de novembre 2026. Le tarif final d’achat reste soumis à la date, aux frais et aux conditions du vendeur.

## Protocole et résultats

L’expérience retient 124 versions de 19 familles sur 3 marques parmi les 135 références. Le modèle utilise la marque, la carrosserie, l’énergie, la boîte et le logarithme de la puissance, sans intégrer le prix showroom aux variables d’entrée. Sandero Streetway et Stepway partagent le même groupe. Les marques disposant de moins de deux familles admissibles restent en consultation documentaire.

La partition réserve les familles Dacia Logan, Porsche Macan et Renault Captur. Sur les 107 autres versions réparties en 16 familles, la validation croisée à cinq plis compare Ridge, Random Forest et CatBoost à une médiane par marque. L’entraînement porte sur le logarithme du prix avec un poids égal par famille. Les erreurs sont calculées en MAD.

| Modèle | MAE CV | RMSE CV | MAE CV moyenne par famille |
|---|---:|---:|---:|
| Ridge | 292 164 | 476 603 | 173 769 |
| Random Forest | 325 122 | 477 364 | 185 183 |
| CatBoost | 317 830 | 505 666 | 178 764 |
| Médiane par marque | 381 634 | 544 898 | 238 453 |

Ridge est sélectionné sur la MAE par famille. Sur les 17 versions des trois familles réservées, il donne une MAE de 121 728 MAD et une RMSE de 156 422 MAD. Les MAE par famille sont de 72 962 MAD pour Logan, 174 583 MAD pour Macan et 44 441 MAD pour Captur. Le test est petit et imparfaitement représentatif. L’importance par permutation y suggère que la puissance porte une grande partie du signal. Les variables sont liées entre elles et la permutation crée parfois des profils peu plausibles. Cette mesure décrit le modèle sans identifier de relation causale.

L’interface propose le montant publié lorsqu’une version est documentée et un estimateur séparé lorsque le profil entre dans les plages observées. Le modèle conserve des erreurs importantes et ne distingue pas les finitions ayant les mêmes caractéristiques d’entrée. Les performances de l’ancienne estimation showroom figurent dans son propre onglet et dans le rapport original.

## Reproduction

Depuis la racine du dépôt, installer les dépendances de `modelisation/requirements.txt`, puis lancer `python construire.py`. Le constructeur produit une page autonome à partir des CSV suivis et de la configuration de validation. Le site Pages reconstruit cette page à chaque publication.

Pour reproduire l’extraction à partir des captures originales, enregistrer les pages liées sous les noms `porsche.html`, `dacia.pdf` et `renault.pdf`. Exécuter `python modules/catalogue/collecter.py CHEMIN_CAPTURES --date YYYY-MM-DD` en donnant la date réelle de capture. Le script nécessite `pdftotext` et suppose les éditions PGR indiquées. Comparer le résultat aux nouvelles grilles avant de publier.
