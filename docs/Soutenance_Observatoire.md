# Soutenance · Observatoire et comparateur intelligent des prix des voitures neuves

**EHTP · 2e année GIS · Bensaid Zakaria et Bouziane Youness**


## Mise à jour du 22 décembre 2026

L’application [est publiée](https://zakaria0624477520-source.github.io/observatoire-prix-auto/). L’onglet **Prix catalogue** permet de retrouver un tarif publié avant remise et d’obtenir une estimation sur les profils couverts. Montrer l’Austral Techno, dont le barème PGR donne 360 000 MAD TTC avant remise, puis comparer ce montant à l’estimation.

La nouvelle cible et ses métriques sont détaillées dans [la note catalogue](../modules/catalogue/README.md). Utiliser les deux protocoles séparément. Le déroulé ci-dessous documente l’expérience showroom d’origine.

## Déroulé sur 15 minutes

| Temps | Support | Message à transmettre |
|---|---|---|
| 0:00–1:15 | Cadrage | Comparer et suivre les prix des voitures neuves au Maroc, en France et en Espagne. L’estimation vise à terme le catalogue marocain avant remise. |
| 1:15–3:00 | Données | Montrer les volumes par source et distinguer une fiche, une version et un relevé daté. |
| 3:00–4:45 | Préparation | Expliquer le rapprochement par libellés avant le contrôle du prix, puis la constitution des groupes par famille. |
| 4:45–6:30 | Modélisation | Présenter Ridge, Random Forest et CatBoost. Expliquer les cinq plis et l’ajout des caractéristiques techniques et d’équipement. |
| 6:30–8:30 | Évaluation | Donner MAE et RMSE, puis expliquer pourquoi les deux métriques peuvent évoluer différemment. |
| 8:30–13:00 | Application | Comparer l’Austral, filtrer les concessions, consulter un historique et utiliser l’estimateur. |
| 13:00–15:00 | Bilan | Distinguer ce que le prototype démontre et ce qui reste à vérifier avant publication. |

## Notes orales

### Cadrage, données et préparation

« Un prix affiché dépend de la finition, du marché et des conditions commerciales. Pour la Toyota Yaris Dynamic+ SP, nous avons observé un montant showroom de 257 000 MAD, une promotion à 220 200 MAD et un montant clé en main de 230 255 MAD. L’observatoire conserve ces montants séparément avec leur date et leur source. »

« La collecte automatisée a réuni 1 144 fiches détaillées Moteur.ma et 967 identifiants Wandaloo. Certains véhicules sont présents sur les deux portails. Nous avons retenu 835 fiches Moteur.ma pour l’expérience, après des contrôles sur les conflits techniques et les données manquantes. Le prix showroom sert de cible provisoire. »

« Les finitions d’une même famille partagent souvent le moteur et la plateforme. Nous les plaçons dans un même groupe pour éviter qu’une finition quasi identique apparaisse dans l’apprentissage et la validation. Les 642 fiches de développement couvrent 224 familles. Le test historique contient 193 fiches provenant de 57 autres familles. »

### Modélisation et évaluation

| Modèle enrichi | MAE moyenne en validation | RMSE moyenne en validation |
|---|---:|---:|
| Ridge | 159 432 MAD | 271 464 MAD |
| Random Forest | 135 031 MAD | 217 015 MAD |
| CatBoost | 104 681 MAD | 180 738 MAD |

« L’empattement, le poids, les équipements et la taille des jantes aident à distinguer des fiches que le premier modèle traitait comme identiques. En validation croisée, les 28 variables réduisent la MAE de CatBoost de 119 996 à 104 681 MAD. La permutation indique que la marque, l’empattement et le poids à vide influencent particulièrement ses prédictions. »

« Sur le test historique, la MAE passe de 118 912 à 105 152 MAD, tandis que la RMSE augmente de 236 567 à 245 300 MAD. La RMSE donne plus de poids aux erreurs extrêmes. Une Bentley Continental GT, affichée à 3,8 millions de MAD, contribue fortement à l’augmentation. Ce test avait déjà été consulté pour le modèle initial. Il faut une nouvelle collecte pour une validation indépendante. »

### Démonstration

1. **Comparaison internationale · 75 s.** Ouvrir la carte et relever les 34 versions couvrant cinq marques. Sélectionner la Porsche 911 Carrera. Montrer le prix conseillé de 1 577 000 MAD au Maroc, 141 500 EUR en France et 159 511 EUR en Espagne. La France affiche un prix TTC. L’Espagne inclut la TVA, le transport et la taxe IEDMT au taux national. Les conditions fiscales marocaines restent à confirmer. Lire l’écart affiché comme une différence entre prix publiés.
2. **Concessions · 50 s.** Filtrer Toyota puis ouvrir une concession. Expliquer que la carte recense 100 fiches pour 17 marques, dont 44 géolocalisées à 43 emplacements, 54 regroupées par ville avec lien Google Maps et 2 sans repère. Plusieurs marques peuvent partager une adresse.
3. **Historique · 55 s.** Utiliser le sélecteur pour présenter une série datée. Lire la catégorie du prix et ouvrir le lien de provenance si la connexion le permet. Les relevés ponctuels laissent des intervalles sans observation.
4. **Estimation · 90 s.** Choisir les fiches Austral Techno et Esprit Alpine à tour de rôle. Ouvrir les équipements, montrer les jantes de 19 et 20 pouces, puis cliquer sur Estimer. Ces fiches illustrent le fonctionnement de l’interface. Pour parler de performance, ouvrir le panneau de validation qui utilise des familles exclues de chaque entraînement.

Pour la répétition, ouvrir à l’avance le fichier index.html du dossier Multimarque. La démo et les cartes fonctionnent hors ligne. Les liens de preuve nécessitent une connexion.

## Questions du jury

- **Les 34 versions ont-elles toutes le même niveau de preuve ?** Les 18 Porsche 911 sont rapprochées par version et puissance publiée sur les trois sites constructeur. Les deux Tesla utilisent le showroom marocain et les prix véhicule européens, avec batterie et autonomie à confirmer. Les deux BYD comparent des références européennes de 2025 à un showroom marocain de 2026. Ces écarts de périmètre figurent dans l’interface.

- **Le modèle apprend-il le tarif catalogue ?** L’expérience mesure le prix showroom Moteur.ma. Pour passer au tarif catalogue, chaque cible doit être rattachée à une source constructeur datée qui identifie la version et confirme le prix avant remise.
- **Pourquoi garder la RMSE si la sélection utilise la MAE ?** La MAE rend l’erreur moyenne lisible en MAD. La RMSE révèle la sensibilité aux erreurs individuelles de grande amplitude.
- **L’écart France–Maroc représente-t-il une économie à l’achat ?** Il représente l’écart entre les montants observés et convertis. Une économie comparable exige de vérifier l’équipement, les taxes, l’immatriculation et la livraison.
- **Pouvez-vous présenter une URL publique ?** La version déployée est accessible par le lien en tête de ce guide. Reconstruire index.html pour la démonstration de secours hors ligne.

## Conclusion à dire

« Le prototype réunit une comparaison entre trois marchés, deux cartes interactives, un historique de prix et un estimateur showroom. La prochaine validation porte sur les tarifs constructeur avant remise et sur des familles nouvellement collectées. »
