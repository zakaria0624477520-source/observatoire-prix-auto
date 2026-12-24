# Observatoire et comparateur intelligent des prix des voitures neuves

[Ouvrir l’application sur GitHub Pages](https://zakaria0624477520-source.github.io/observatoire-prix-auto/)

**EHTP · 2e année GIS · Bensaid Zakaria et Bouziane Youness**

L’application en ligne présente la dernière version. Pour une copie locale à jour, reconstruire `index.html` avec les commandes ci-dessous, puis l’ouvrir dans un navigateur. Les liens vers les sources nécessitent une connexion.


## Organisation du dépôt

```text
observatoire-prix-auto/
├── .github/workflows/pages.yml   # Déploiement automatique GitHub Pages
├── docs/                         # Rapport PDF et guide de soutenance
├── data/                         # Jeux de données structurés (CSV, SQLite, JSON)
│   ├── catalogue/                # Tarifs catalogue Maroc (PGR, Porsche, brochures)
│   ├── comparateur/              # Relevés MA / FR / ES et base portails SQLite
│   ├── historique/               # Séries temporelles de prix observés
│   ├── modelisation/             # Jeu enrichi, partition, scores et prédictions
│   ├── reseau/                   # Données des concessions au Maroc
│   └── suivi_dacia/              # Relevés datés Dacia
├── src/                          # Code source (collecte et modélisation)
│   ├── collecte/
│   │   ├── catalogue/            # Extraction des tarifs catalogue
│   │   ├── moteur/               # Scripts de collecte Moteur.ma
│   │   ├── suivi_dacia/          # Scripts de suivi des prix Dacia
│   │   └── wandaloo/             # Scripts de collecte Wandaloo
│   └── modelisation/             # Entraînement, validation croisée et export
├── app/                          # Sources et assets de l'application web
│   ├── catalogue/                # Vue Prix catalogue
│   ├── comparateur/              # Vue Comparaison internationale
│   ├── historique/               # Vue Historique des prix
│   ├── interface/                # Interface commune et thème
│   ├── modelisation/             # Estimateur showroom embarqué (JS/HTML)
│   └── reseau/                   # Carte des concessions et Leaflet
├── construire.py                 # Script de reconstruction de index.html
├── index.html                    # Application web déployée (GitHub Pages)
└── requirements.txt              # Dépendances Python
```

## Prix catalogue au Maroc

L’onglet **Prix catalogue** présente 135 tarifs documentés et permet de calculer une estimation sur les profils couverts. L’étude utilise 124 versions de trois marques, avec un test réservé par famille. Le modèle Ridge donne une MAE de 121 728 MAD sur les 17 versions réservées. Les données, les sources et les limites figurent dans [le dossier catalogue](app/catalogue/README.md).

Le [rapport PDF d’origine](docs/Rapport_complet.pdf) décrit l’expérience showroom. La note du dossier catalogue documente l’extension postérieure à ce rapport.

## Comparaison internationale · 34 versions

Les 22 ajouts couvrent Porsche 911, Tesla Model 3 et Model Y et BYD Atto 3. Les prix européens BYD de 2025 servent de références historiques. Les colonnes conditions et evidence détaillent la portée de ces comparaisons.

Le lot initial couvre les Dacia Sandero et Bigster ainsi que les Renault Austral, Captur, Clio VI et Rafale. Le fichier `data/comparateur/comparaisons.csv` contient 93 relevés complémentaires dont les 27 relevés initiaux avec leurs sources. Pour les neuf versions ajoutées, les conversions du 12 décembre utilisent le taux commun du 9 décembre de 11,0209 MAD/EUR. La date de consultation des pages indexées peut différer de leur date de mise à jour. Les prix de départ peuvent inclure des remises. Les montants indiqués dans les captures Clio proviennent de minPrice pour chaque version hybride BVH4 de 160 ch. Les frais et les équipements nécessitent une vérification avant toute conclusion sur le coût réel.

## Démonstration en trois étapes

1. **Carte des prix** — Sélectionner l’Austral Techno puis la France. Le prix publié de 43 400 € correspond à 478 307,06 MAD au taux du 9 décembre 2026. Le prix marocain de 360 000 MAD sert de référence. Vérifier les conditions et les équipements dans le panneau du pays.
2. **Concessions et historique** — Filtrer les points de vente par marque. Dans l’historique, choisir une version et consulter la date et la provenance de chaque relevé.
3. **Prix catalogue** — Chercher « Austral Techno », relever le tarif public TTC avant remise du barème PGR, puis reprendre les caractéristiques et calculer l’estimation pour comparer les deux montants.

## Données et méthode

| Ressource | Contenu |
|---|---|
| [Collecte](src/collecte/) | Scripts Python pour les portails Moteur.ma et Wandaloo |
| [Comparateur](data/comparateur/) | 2 111 fiches de portails dans SQLite, 165 rapprochements candidats et relevés internationaux en CSV |
| [Réseau](app/reseau/) | 100 fiches, 17 marques, fond de carte et bibliothèque Leaflet |
| [Historique](data/historique/) | 47 observations pour 14 versions |
| [Données du modèle](data/modelisation/enrichi.csv) | 835 fiches marocaines, caractéristiques, URL et empreintes des captures |
| [Partition](data/modelisation/partition.csv) | 642 lignes de développement et 193 lignes réservées, regroupées par famille |

Le modèle historique de l’onglet **Prix showroom** utilise les prix showroom au 8 décembre 2026. L’estimateur catalogue est évalué sur son propre échantillon. Les montants clé en main et les promotions ont leur propre interprétation. Les comparaisons entre pays dépendent des frais et des équipements couverts.

## Évaluation

| Modèle à 28 variables | MAE sur cinq plis | RMSE sur cinq plis |
|---|---:|---:|
| Ridge | 159 432 MAD | 271 464 MAD |
| Random Forest | 135 031 MAD | 217 015 MAD |
| CatBoost | 104 681 MAD | 180 738 MAD |

Le test historique de CatBoost donne une MAE de 105 152 MAD et une RMSE de 245 300 MAD. Ces familles avaient déjà servi à évaluer la première version. La dernière page du [rapport complet](docs/Rapport_complet.pdf) présente les résultats du modèle intégré. Les sept premières pages documentent l’étude initiale. Voir aussi le [guide de soutenance](docs/Soutenance_Observatoire.md).

## Reconstruction dans CMD

Depuis le dossier contenant construire.py, utiliser Python 3.12 pour reproduire l’environnement. Le script génère la page dans un dossier temporaire et remplace index.html après succès.

    py -3.12 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe construire.py

Pour recalculer les scores à partir des données fournies, lancer les commandes suivantes avant la reconstruction.

    .venv\Scripts\python.exe src\modelisation\evaluation.py
    .venv\Scripts\python.exe src\modelisation\test_reserve.py data\modelisation\predictions_holdout.csv

Les chiffres du texte explicatif correspondent à cette édition de décembre 2026. Toute nouvelle collecte exige une révision des résultats et du texte. Les collecteurs utilisent les captures initiales et les pages des sites. Les archives brutes des portails restent externes au dépôt. Le CSV enrichi suffit à l’entraînement. Pour reconstruire ses caractéristiques depuis les captures originales, passer le chemin de 2026-12-08.zip à src/modelisation/extraire.py.

## Publication GitHub Pages

GitHub Actions reconstruit et publie la page à chaque mise à jour de main. Le workflow « Publier l’observatoire » peut également être lancé manuellement. Le lien vers le site est en tête de ce document.

La carte des concessions affiche 100 fiches pour 17 marques, dont 44 géolocalisées à 43 emplacements, 54 regroupées par ville avec lien Google Maps et 2 sans repère. Plusieurs marques peuvent partager une adresse. Le fichier `data/reseau/reseau_complementaire.csv` documente les sources des nouveaux repères. Les réseaux ne sont pas exhaustifs.

## Carte interactive des concessions

Le fond géographique Natural Earth à 1:50 millions est intégré au fichier HTML. Il sert à la vue régionale. Le fond Satellite inclut la mosaïque NASA Blue Marble de février 2004 et utilise Esri pour les détails en ligne. Le choix Plan de rues charge les tuiles OpenStreetMap à la demande avec une connexion Internet. En cas d’échec, la carte reprend le fond intégré.

Le regroupement dépend du zoom et de la taille de l’écran. Chaque nombre correspond à des fiches proches à l’écran. Les libellés des groupes indiquent au maximum deux villes. Pour compter les fiches d’une commune, utiliser le filtre de ville. Les fiches de statut ville restent rattachées à un repère indicatif, sans coordonnées de concession dans le CSV.
