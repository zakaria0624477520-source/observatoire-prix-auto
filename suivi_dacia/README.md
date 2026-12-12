# Suivi des prix de départ Dacia

Python 3.10 ou supérieur avec la base de fuseaux IANA installée. Sous Windows, si nécessaire, installer `tzdata` avec `py -m pip install tzdata`.

```
python relever.py --sortie releve_dacia_001
```

Choisir un nouveau dossier à chaque collecte. Le dossier contient les deux pages capturées et `releve.csv`. Chaque ligne associe un code de version à un prix de départ en MAD, un horodatage local, une URL et une empreinte SHA-256. Une version absente est signalée sans montant. Une page invalide interrompt la collecte.

Pour contrôler le parseur, passer `--captures chemin/vers/captures` avec les fichiers `logan-berline.html` et `sandero-citadine.html`. Le résultat porte le statut rejeu et sa date est laissée vide. Les prix de départ publiés, les tarifs catalogue avant remise et les promotions doivent être suivis séparément.

Le dépôt public contient les données extraites et les empreintes SHA-256. Les captures HTML brutes sont conservées localement pour le contrôle des sources.
