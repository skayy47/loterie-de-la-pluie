-- 01_schema.sql : base dw_pluie, 4 schémas, 22 tables (ULTRAPLAN P2.2)
-- Exécuter dans SSMS (F5) ou : sqlcmd -S . -E -f 65001 -i sql/01_schema.sql
USE master;
GO
IF DB_ID('dw_pluie') IS NOT NULL
BEGIN
  ALTER DATABASE dw_pluie SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
  DROP DATABASE dw_pluie;
END
GO
CREATE DATABASE dw_pluie COLLATE French_100_CI_AS_SC_UTF8;
GO
USE dw_pluie;
GO
CREATE SCHEMA audit;
GO
CREATE SCHEMA ref;
GO
CREATE SCHEMA stg;
GO
CREATE SCHEMA dw;
GO

-- ========== AUDIT ==========
CREATE TABLE audit.etl_run (
  run_id          INT IDENTITY(1,1) PRIMARY KEY,
  package_name    NVARCHAR(60) NOT NULL,
  debut           DATETIME2(0) NOT NULL DEFAULT SYSDATETIME(),
  fin             DATETIME2(0) NULL,
  lignes_lues     BIGINT NULL,
  lignes_ecrites  BIGINT NULL,
  lignes_rejetees BIGINT NULL,
  statut          NVARCHAR(10) NOT NULL DEFAULT N'EN COURS'
);
CREATE TABLE audit.dq_rejets (
  id          BIGINT IDENTITY(1,1) PRIMARY KEY,
  package_name NVARCHAR(60),
  source      NVARCHAR(40),
  raison      NVARCHAR(200),
  ligne       NVARCHAR(MAX),
  date_rejet  DATETIME2(0) DEFAULT SYSDATETIME()
);

-- ========== RÉFÉRENTIELS ==========
CREATE TABLE ref.pays (
  fao_code INT PRIMARY KEY, iso3 CHAR(3) NOT NULL, nom_fr NVARCHAR(60) NOT NULL,
  nom_fao NVARCHAR(80) NOT NULL, region NVARCHAR(30) NOT NULL
);
CREATE TABLE ref.culture (
  fao_item_code INT PRIMARY KEY, nom_fao NVARCHAR(60) NOT NULL,
  nom_fr NVARCHAR(40) NOT NULL, famille NVARCHAR(30) NOT NULL
);
CREATE TABLE ref.produit_ministere (
  produit_ministere NVARCHAR(80) PRIMARY KEY, fao_item_code INT NOT NULL
);

-- ========== STAGING ==========
CREATE TABLE stg.fao_production (area_code INT, item_code INT, element_code INT, annee INT,
  unite NVARCHAR(20), valeur DECIMAL(18,4), flag NVARCHAR(4));
CREATE TABLE stg.fao_prix (area_code INT, item_code INT, annee INT, valeur DECIMAL(18,4), flag NVARCHAR(4));
CREATE TABLE stg.fao_terres (area_code INT, item_code INT, element_code INT, annee INT,
  unite NVARCHAR(20), valeur DECIMAL(18,4), flag NVARCHAR(4));
CREATE TABLE stg.pluie_mensuelle (iso3 CHAR(3), annee INT, mois INT, pluie_mm DECIMAL(10,2));
CREATE TABLE stg.ministere (campagne NVARCHAR(9), filiere NVARCHAR(40), produit NVARCHAR(80),
  indicateur NVARCHAR(40), valeur DECIMAL(18,4));
CREATE TABLE stg.fao_flags (flag NVARCHAR(4), libelle NVARCHAR(120));

-- ========== DIMENSIONS ==========
CREATE TABLE dw.dim_pays (pays_sk INT IDENTITY(1,1) PRIMARY KEY, fao_code INT UNIQUE,
  iso3 CHAR(3), nom_fr NVARCHAR(60), region NVARCHAR(30));
CREATE TABLE dw.dim_culture (culture_sk INT IDENTITY(1,1) PRIMARY KEY, fao_item_code INT UNIQUE,
  nom_fr NVARCHAR(40), famille NVARCHAR(30));
CREATE TABLE dw.dim_temps (annee_sk INT PRIMARY KEY, annee INT, decennie NVARCHAR(10), campagne NVARCHAR(9));
CREATE TABLE dw.dim_mois (mois_sk INT PRIMARY KEY, annee INT, mois INT, nom_mois NVARCHAR(12),
  annee_campagne INT, saison NVARCHAR(10));
CREATE TABLE dw.dim_qualite (qualite_sk INT IDENTITY(1,1) PRIMARY KEY, flag NVARCHAR(4) UNIQUE, libelle NVARCHAR(120));

-- ========== FAITS ==========
CREATE TABLE dw.fait_production (
  pays_sk INT NOT NULL REFERENCES dw.dim_pays, culture_sk INT NOT NULL REFERENCES dw.dim_culture,
  annee_sk INT NOT NULL REFERENCES dw.dim_temps, qualite_sk INT NULL REFERENCES dw.dim_qualite,
  superficie_ha DECIMAL(18,2), production_t DECIMAL(18,2), rendement_kg_ha DECIMAL(12,2),
  rendement_calcule BIT NOT NULL DEFAULT 0,
  CONSTRAINT pk_fait_production PRIMARY KEY (pays_sk, culture_sk, annee_sk));
CREATE TABLE dw.fait_prix (
  pays_sk INT NOT NULL REFERENCES dw.dim_pays, culture_sk INT NOT NULL REFERENCES dw.dim_culture,
  annee_sk INT NOT NULL REFERENCES dw.dim_temps, qualite_sk INT NULL REFERENCES dw.dim_qualite,
  prix_usd_t DECIMAL(12,2),
  CONSTRAINT pk_fait_prix PRIMARY KEY (pays_sk, culture_sk, annee_sk));
CREATE TABLE dw.fait_terres (
  pays_sk INT NOT NULL REFERENCES dw.dim_pays, annee_sk INT NOT NULL REFERENCES dw.dim_temps,
  terres_cultivees_kha DECIMAL(12,2), terres_irriguees_kha DECIMAL(12,2), part_irriguee_pct DECIMAL(6,2),
  CONSTRAINT pk_fait_terres PRIMARY KEY (pays_sk, annee_sk));
CREATE TABLE dw.fait_climat_mensuel (
  pays_sk INT NOT NULL REFERENCES dw.dim_pays, mois_sk INT NOT NULL REFERENCES dw.dim_mois,
  pluie_mm DECIMAL(10,2),
  CONSTRAINT pk_fait_climat_mensuel PRIMARY KEY (pays_sk, mois_sk));
CREATE TABLE dw.fait_climat_campagne (
  pays_sk INT NOT NULL REFERENCES dw.dim_pays, annee_sk INT NOT NULL REFERENCES dw.dim_temps,
  pluie_mm DECIMAL(10,2), anomalie_pct DECIMAL(7,2), classe NVARCHAR(10),
  CONSTRAINT pk_fait_climat_campagne PRIMARY KEY (pays_sk, annee_sk));
CREATE TABLE dw.fait_controle_maroc (
  culture_sk INT NOT NULL REFERENCES dw.dim_culture, annee_sk INT NOT NULL REFERENCES dw.dim_temps,
  production_fao_t DECIMAL(18,2), production_ministere_t DECIMAL(18,2), ecart_pct DECIMAL(8,2),
  CONSTRAINT pk_fait_controle_maroc PRIMARY KEY (culture_sk, annee_sk));
GO
SELECT COUNT(*) AS nb_tables FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE='BASE TABLE'; -- attendu : 22
GO
