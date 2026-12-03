# P99_Hello : ton premier package SSIS (30 min, chacun le refait)

> But : charger le CSV des 19 pays dans SQL Server avec SSIS, et comprendre les 2 étages d'un package (flux de contrôle, flux de données).
> Résultat attendu : **19 lignes** dans `dbo.test_hello`, et pour le Maroc **18,2 / 23,4 / 68,3**.
> Le package de référence (fait par Oussama le 17/11, testé) est `ssis/LoteriePluie/P99_Hello.dtsx` : compare avec le tien si tu bloques.

## Avant de commencer (une fois)

- SQL Server 2025 Developer, SSMS, Visual Studio 2022 + extension SSIS installés (voir JOURNAL 0.8).
- Base `dw_pluie` créée : dans SSMS, ouvrir `sql/01_schema.sql` → F5 → la dernière ligne doit afficher **22**.
- Dans SSMS, nouvelle requête sur `dw_pluie` :

```sql
CREATE TABLE dbo.test_hello (
  country NVARCHAR(60) NOT NULL,
  irrigation_share_pct DECIMAL(6,2),
  rain_variability_pct DECIMAL(6,2),
  wheat_volatility_pct DECIMAL(6,2));
```

## 1. Créer le projet

1. Visual Studio → *Create a new project* → chercher **Integration Services Project** → nom `LoteriePluie`.
2. Clic droit sur le projet → *Properties* → *Configuration Properties* → *General* → **TargetServerVersion = SQL Server 2025** (ou la plus récente proposée ; elle doit correspondre au serveur, sinon le déploiement dans SSISDB plantera plus tard).
3. Renommer `Package.dtsx` en `P99_Hello.dtsx`.

## 2. Les deux connexions (en bas, *Connection Managers*)

1. Clic droit → *New Flat File Connection* → nom `CSV headline_wheat_volatility` → fichier `data/preview/headline_wheat_volatility.csv`.
   - *Code page* : **65001 (UTF-8)**. *Text qualifier* : `"`. Cocher **Column names in the first data row**.
   - Onglet *Advanced* : `country` = **string [DT_STR]**, largeur 60 ; les 3 autres = **numeric [DT_NUMERIC]**, précision 6, échelle 2.
   - Onglet *Preview* : tu dois voir Cyprus, Morocco, Portugal…
2. Clic droit → *New OLE DB Connection* → *New* → serveur `localhost`, authentification Windows, base `dw_pluie` → *Test Connection*.
   - Fournisseur : **Microsoft OLE DB Driver 19 for SQL Server**. Si erreur de certificat : *Use Encryption for Data* = **Optional**.

## 3. Flux de contrôle (l'ordre des tâches)

1. Glisser une **Execute SQL Task** → nom `SQL Vider test_hello` → connexion `dw_pluie` → SQL : `TRUNCATE TABLE dbo.test_hello;`
2. Glisser une **Data Flow Task** → nom `DFT Charger le CSV`.
3. Relier la flèche verte de la tâche SQL vers la Data Flow Task (= contrainte de précédence « succès »).

**Pourquoi vider d'abord ?** Pour que relancer le package donne toujours 19 lignes, pas 38 (rechargement idempotent).

> Les noms d'objets SSIS ne peuvent pas contenir `. / \ : [ ] =` : écris `test_hello`, pas `dbo.test_hello`.

## 4. Flux de données (le chemin des lignes)

Double-clic sur la Data Flow Task, puis :

1. **Flat File Source** → connexion CSV.
2. **Data Conversion** → cocher `country` → type **Unicode string [DT_WSTR]**, longueur 60 → alias `country_u`.
   **Pourquoi ?** Le CSV est en UTF-8 (texte « non Unicode » pour SSIS) et la colonne SQL est en NVARCHAR (Unicode). Sans conversion : erreur « cannot convert between unicode and non-unicode string data types ». C'est l'erreur SSIS n° 1 : à connaître.
3. **Row Count** → créer la variable `User::nb_lignes` (Int32) → la choisir dans *VariableName*.
4. **OLE DB Destination** → connexion `dw_pluie` → *Table or view - fast load* → `[dbo].[test_hello]`.
   - Onglet *Mappings* : `country_u` → `country` (**pas** `country`), les 3 nombres → mêmes noms.
5. Relier : Source → Conversion → Row Count → Destination (flèches bleues).

## 5. Exécuter et vérifier

1. **F5**. Toutes les boîtes passent au vert ✔ ; sur la flèche vers la destination : **19 rows**.
2. Dans SSMS :

```sql
SELECT COUNT(*) FROM dbo.test_hello;                            -- 19
SELECT * FROM dbo.test_hello WHERE country = 'Morocco';         -- 18.20 | 23.40 | 68.30
```

3. Relance F5 : toujours **19** (grâce au TRUNCATE).
4. Écris ton entrée « Prise en main » dans le JOURNAL (ce qui a bloqué + comment tu l'as réglé).

## Si ça bloque

| Erreur | Cause | Solution |
|---|---|---|
| Croix rouge sur la destination, « unicode and non-unicode » | conversion oubliée ou mauvais mapping | mapper `country_u`, pas `country` |
| « The object name … is not valid » | un point dans un nom | renommer sans `.` |
| Login / certificat à la connexion | chiffrement obligatoire du pilote 19 | *Use Encryption for Data* = Optional |
| Données « Morocco" » avec guillemets | qualificateur de texte vide | *Text qualifier* = `"` |
| Package lancé depuis la ligne de commande | | `dtexec /F "ssis\LoteriePluie\P99_Hello.dtsx"` → `DTSER_SUCCESS (0)` |

## À savoir dire au jury

- **Flux de contrôle** = l'ordre des tâches (vider, puis charger). **Flux de données** = le chemin des lignes (source → transformations → destination).
- **Data Conversion** parce que SSIS distingue texte Unicode (DT_WSTR) et non Unicode (DT_STR).
- **Row Count** compte les lignes dans une variable : c'est le début de notre audit (`audit.etl_run`).
