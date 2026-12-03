// Définition des packages P01 … P08 + P00 (ULTRAPLAN P4). Chaque package suit le patron commun de LP.Audit.
using System;
using System.Collections.Generic;
using Microsoft.SqlServer.Dts.Runtime;
using Microsoft.SqlServer.Dts.Pipeline.Wrapper;
using RT = Microsoft.SqlServer.Dts.Runtime.Wrapper;

public static class Pk {
  const string Years = "[Year] >= @[$Project::AnneeDebut] && [Year] <= @[$Project::AnneeFin] && !ISNULL([Value])";
  static readonly RT.DataType I4 = RT.DataType.DT_I4;

  // Littéral de chaîne SSIS : "texte" avec \ et " échappés.
  static string Q(string s) { return "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\""; }
  static string Ps(string script) { return Q("-NoProfile -ExecutionPolicy Bypass -File \"") + " + @[$Project::ScriptDir] + " + Q(script + "\" "); }
  static string UnzipArgs(string zip, string sub) {
    return Ps("unzip.ps1") + " + " + Q("-Zip \"") + " + @[$Project::RawDir] + " + Q(zip + ".zip\" -Dest \"") +
           " + @[$Project::RawDir] + " + Q("tmp\\" + sub + "\"");
  }
  static string RawPath(string rel) { return "@[$Project::RawDir] + " + Q(rel); }

  static Col[] FaoCols(bool cpc, bool months, bool note) {
    List<Col> c = new List<Col>();
    c.Add(Col.I("Area Code")); c.Add(Col.S("Area Code (M49)", 10)); c.Add(Col.S("Area", 120));
    c.Add(Col.I("Item Code")); if (cpc) c.Add(Col.S("Item Code (CPC)", 20)); c.Add(Col.S("Item", 200));
    c.Add(Col.I("Element Code")); c.Add(Col.S("Element", 120)); c.Add(Col.S("Year Code", 10)); c.Add(Col.I("Year"));
    if (months) { c.Add(Col.S("Months Code", 10)); c.Add(Col.S("Months", 40)); }
    c.Add(Col.S("Unit", 20)); c.Add(Col.N("Value", 18, 4)); c.Add(Col.S("Flag", 4));
    if (note) c.Add(Col.S("Note", 2000));
    return c.ToArray();
  }

  // P01, P02, P03 : même patron, seuls le fichier, le filtre et la cible changent.
  static void FaoExtract(string name, string desc, string zip, string sub, Col[] cols, string filter, bool lookupCulture,
                         string stg, Dictionary<string, string> map) {
    Package p = LP.NewPackage(name, desc);
    ConnectionManager db = LP.DbOf(p);
    TaskHost unzip = LP.Process(p, "EPT Decompresser le ZIP", UnzipArgs(zip, sub));
    TaskHost trunc = LP.Sql(p.Executables, db, "SQL Vider la cible", "TRUNCATE TABLE " + stg + ";", null);
    TaskHost th;
    Flow f = LP.DataFlow(p, "DFT Filtrer et charger", out th);
    ConnectionManager ff = LP.FlatFile(p, "FF " + zip, RawPath("tmp\\" + sub + "\\" + zip + ".csv"), cols, true);
    IDTSComponentMetaData100 src = f.FlatSource("Source CSV FAOSTAT", ff);
    IDTSComponentMetaData100 rcIn = f.RowCount(src.OutputCollection[0], "RC Lignes lues", "User::NbLues");
    IDTSComponentMetaData100 cs = f.Split(rcIn.OutputCollection[0], "CSPL Annees et elements", new string[][] { new string[] { "Garder", filter } }, "Hors perimetre");
    IDTSComponentMetaData100 lp = f.Lookup(f.Out(cs, "Garder"), "LKP Pays du perimetre", db, "SELECT fao_code FROM ref.pays",
                                           "Area Code", "fao_code", new string[0], new RT.DataType[0], true);
    IDTSOutput100 last = f.Out(lp, "Lookup Match Output");
    if (lookupCulture) {
      IDTSComponentMetaData100 lc = f.Lookup(last, "LKP Cultures du perimetre", db, "SELECT fao_item_code FROM ref.culture",
                                             "Item Code", "fao_item_code", new string[0], new RT.DataType[0], true);
      last = f.Out(lc, "Lookup Match Output");
    }
    IDTSComponentMetaData100 dc = f.ToUnicode(last, "DC Texte en Unicode", new string[] { "Unit", "Flag" }, new int[] { 20, 4 });
    IDTSComponentMetaData100 rcOut = f.RowCount(dc.OutputCollection[0], "RC Lignes ecrites", "User::NbEcrites");
    f.Dest(rcOut.OutputCollection[0], "DST " + stg.Replace(".", "_"), db, stg, map);
    LP.Audit(p, new List<Executable> { unzip, trunc, th });
  }

  public static void P01() {
    FaoExtract("P01_Extract_FAO_Production", "FAOSTAT production (545 Mo, 4,2 M lignes) -> stg.fao_production (12 735 attendues)",
      "Production_Crops_Livestock_E_All_Data_(Normalized)", "prod", FaoCols(true, false, true),
      Years + " && ([Element Code] == 5312 || [Element Code] == 5412 || [Element Code] == 5510)", true, "stg.fao_production",
      LP.M("Area Code", "area_code", "Item Code", "item_code", "Element Code", "element_code", "Year", "annee", "Unit_u", "unite", "Value", "valeur", "Flag_u", "flag"));
  }
  public static void P02() {
    FaoExtract("P02_Extract_FAO_Prix", "FAOSTAT prix producteur USD/t annuels -> stg.fao_prix (3 254 attendues)",
      "Prices_E_All_Data_(Normalized)", "prix", FaoCols(true, true, false),
      Years + " && [Element Code] == 5532 && [Months] == \"Annual value\"", true, "stg.fao_prix",
      LP.M("Area Code", "area_code", "Item Code", "item_code", "Year", "annee", "Value", "valeur", "Flag_u", "flag"));
  }
  public static void P03() {
    FaoExtract("P03_Extract_FAO_Terres", "FAOSTAT terres cultivées et irriguées -> stg.fao_terres (456 pays-années attendus)",
      "Inputs_LandUse_E_All_Data_(Normalized)", "terres", FaoCols(false, false, true),
      Years + " && ([Item Code] == 6620 || [Item Code] == 6690) && ([Element Code] == 5110 || [Element Code] == 7252)", false, "stg.fao_terres",
      LP.M("Area Code", "area_code", "Item Code", "item_code", "Element Code", "element_code", "Year", "annee", "Unit_u", "unite", "Value", "valeur", "Flag_u", "flag"));
  }

  public static void P04() {
    Package p = LP.NewPackage("P04_Extract_Pluie_API", "API Banque mondiale (CCKP, JSON) -> stg.pluie_mensuelle (5 700 attendues), repli sur la copie locale");
    ConnectionManager db = LP.DbOf(p);
    TaskHost api = LP.Process(p, "EPT Telecharger API Banque mondiale",
      Ps("pluie_api.ps1") + " + " + Q("-RawDir \"") + " + @[$Project::RawDir] + " + Q(".\" -AnneeDebut ") +
      " + (DT_WSTR,4)@[$Project::AnneeDebut] + " + Q(" -AnneeFin ") + " + (DT_WSTR,4)@[$Project::AnneeFin]");
    TaskHost trunc = LP.Sql(p.Executables, db, "SQL Vider la cible", "TRUNCATE TABLE stg.pluie_mensuelle;", null);
    TaskHost th;
    Flow f = LP.DataFlow(p, "DFT Charger la pluie", out th);
    ConnectionManager ff = LP.FlatFile(p, "FF pluie_mensuelle", RawPath("tmp\\pluie\\pluie_mensuelle.csv"),
      new Col[] { Col.S("iso3", 3), Col.I("annee"), Col.I("mois"), Col.N("pluie_mm", 10, 2) }, true);
    IDTSComponentMetaData100 src = f.FlatSource("Source CSV pluie", ff);
    IDTSComponentMetaData100 rcIn = f.RowCount(src.OutputCollection[0], "RC Lignes lues", "User::NbLues");
    IDTSComponentMetaData100 rcOut = f.RowCount(rcIn.OutputCollection[0], "RC Lignes ecrites", "User::NbEcrites");
    f.Dest(rcOut.OutputCollection[0], "DST stg_pluie_mensuelle", db, "stg.pluie_mensuelle", null);
    LP.Audit(p, new List<Executable> { api, trunc, th });
  }

  public static void P06() {
    Package p = LP.NewPackage("P06_Load_Dimensions", "Dimensions : pays, cultures, temps (24), mois (300), qualité (flags FAO)");
    ConnectionManager db = LP.DbOf(p);
    string reseed = "IF (SELECT last_value FROM sys.identity_columns WHERE object_id = OBJECT_ID('{0}')) IS NOT NULL DBCC CHECKIDENT('{0}', RESEED, 0);\n";
    TaskHost vider = LP.Sql(p.Executables, db, "SQL Vider faits puis dimensions",
      "DELETE FROM dw.fait_controle_maroc; DELETE FROM dw.fait_production; DELETE FROM dw.fait_prix; DELETE FROM dw.fait_terres;\n" +
      "DELETE FROM dw.fait_climat_mensuel; DELETE FROM dw.fait_climat_campagne;\n" +
      "DELETE FROM dw.dim_pays; DELETE FROM dw.dim_culture; DELETE FROM dw.dim_qualite; DELETE FROM dw.dim_temps; DELETE FROM dw.dim_mois;\n" +
      string.Format(reseed, "dw.dim_pays") + string.Format(reseed, "dw.dim_culture") + string.Format(reseed, "dw.dim_qualite") +
      "TRUNCATE TABLE stg.fao_flags;", null);
    TaskHost ref_ = LP.Sql(p.Executables, db, "SQL Charger dim_pays et dim_culture",
      "INSERT INTO dw.dim_pays (fao_code, iso3, nom_fr, region) SELECT fao_code, iso3, nom_fr, region FROM ref.pays ORDER BY fao_code;\n" +
      "INSERT INTO dw.dim_culture (fao_item_code, nom_fr, famille) SELECT fao_item_code, nom_fr, famille FROM ref.culture ORDER BY fao_item_code;", null);
    TaskHost temps = LP.Sql(p.Executables, db, "SQL Generer dim_temps et dim_mois",
      "INSERT INTO dw.dim_temps (annee_sk, annee, decennie, campagne)\n" +
      "SELECT v.a, v.a, CONCAT(v.a/10*10, 's'), CONCAT(v.a-1, '/', v.a)\n" +
      "FROM (SELECT TOP (24) 1999 + ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS a FROM sys.all_objects) v;\n" +
      "INSERT INTO dw.dim_mois (mois_sk, annee, mois, nom_mois, annee_campagne, saison)\n" +
      "SELECT y.a*100 + m.m, y.a, m.m, FORMAT(DATEFROMPARTS(y.a, m.m, 1), 'MMMM', 'fr-FR'),\n" +
      "       CASE WHEN m.m >= 9 THEN y.a + 1 ELSE y.a END,\n" +
      "       CASE WHEN m.m IN (9,10,11) THEN N'Automne' WHEN m.m IN (12,1,2) THEN N'Hiver' WHEN m.m IN (3,4,5) THEN N'Printemps' ELSE N'Été' END\n" +
      "FROM (SELECT TOP (25) 1998 + ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS a FROM sys.all_objects) y\n" +
      "CROSS JOIN (SELECT TOP (12) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) AS m FROM sys.all_objects) m;", null);
    TaskHost th;
    Flow f = LP.DataFlow(p, "DFT Charger les flags FAO", out th);
    Col[] fc = new Col[] { Col.S("Flag", 4), Col.S("Description", 120) };
    string[][] files = new string[][] {
      new string[] { "FF flags production", "tmp\\prod\\Production_Crops_Livestock_E_Flags.csv" },
      new string[] { "FF flags prix", "tmp\\prix\\Prices_E_Flags.csv" } };
    int k = 0;
    foreach (string[] fl in files) {
      ConnectionManager ff = LP.FlatFile(p, fl[0], RawPath(fl[1]), fc, true);
      ff.Properties["TextQualifier"].SetValue(ff, "<none>");
      IDTSComponentMetaData100 src = f.FlatSource("Source " + fl[0], ff);
      IDTSComponentMetaData100 rc = f.RowCount(src.OutputCollection[0], "RC Lignes lues " + k, "User::NbLues");
      IDTSComponentMetaData100 dc = f.ToUnicode(rc.OutputCollection[0], "DC Unicode " + k, new string[] { "Flag", "Description" }, new int[] { 4, 120 });
      f.Dest(dc.OutputCollection[0], "DST stg_fao_flags " + k, db, "stg.fao_flags", LP.M("Flag_u", "flag", "Description_u", "libelle"));
      k++;
    }
    TaskHost qual = LP.Sql(p.Executables, db, "SQL Charger dim_qualite",
      "INSERT INTO dw.dim_qualite (flag, libelle) SELECT LTRIM(RTRIM(flag)), MIN(LTRIM(RTRIM(libelle))) FROM stg.fao_flags GROUP BY LTRIM(RTRIM(flag)) ORDER BY 1;", null);
    LP.Audit(p, new List<Executable> { vider, ref_, temps, th, qual });
  }

  public static void P07() {
    Package p = LP.NewPackage("P07_Load_Faits", "Faits : production (pivot long -> large), prix, terres, climat mensuel, climat de campagne");
    ConnectionManager db = LP.DbOf(p);
    RT.DataType[] i4 = new RT.DataType[] { I4 };
    TaskHost vider = LP.Sql(p.Executables, db, "SQL Vider les faits",
      "TRUNCATE TABLE dw.fait_production; TRUNCATE TABLE dw.fait_prix; TRUNCATE TABLE dw.fait_terres;\n" +
      "TRUNCATE TABLE dw.fait_climat_mensuel; TRUNCATE TABLE dw.fait_climat_campagne;\n" +
      "DELETE FROM audit.dq_rejets WHERE package_name = N'P07_Load_Faits';", null);

    // --- Production : pivot, recherches des clés, rejets, rendement recalculé si absent
    TaskHost thP;
    Flow f = LP.DataFlow(p, "DFT Fait production", out thP);
    IDTSComponentMetaData100 s = f.SqlSource("Source pivot stg_fao_production", db,
      "SELECT area_code, item_code, annee,\n" +
      "  MAX(CASE WHEN element_code = 5312 THEN valeur END) AS superficie_ha,\n" +
      "  MAX(CASE WHEN element_code = 5510 THEN valeur END) AS production_t,\n" +
      "  MAX(CASE WHEN element_code = 5412 THEN valeur END) AS rendement_kg_ha,\n" +
      "  MAX(CASE WHEN element_code = 5510 THEN flag END) AS flag\n" +
      "FROM stg.fao_production GROUP BY area_code, item_code, annee");
    IDTSComponentMetaData100 rc = f.RowCount(s.OutputCollection[0], "RC Lignes lues", "User::NbLues");
    IDTSComponentMetaData100 l1 = f.Lookup(rc.OutputCollection[0], "LKP dim_pays", db, "SELECT fao_code, pays_sk FROM dw.dim_pays", "area_code", "fao_code", new string[] { "pays_sk" }, i4, true);
    IDTSComponentMetaData100 l2 = f.Lookup(f.Out(l1, "Lookup Match Output"), "LKP dim_culture", db, "SELECT fao_item_code, culture_sk FROM dw.dim_culture", "item_code", "fao_item_code", new string[] { "culture_sk" }, i4, true);
    IDTSComponentMetaData100 l3 = f.Lookup(f.Out(l2, "Lookup Match Output"), "LKP dim_qualite (facultatif)", db, "SELECT flag, qualite_sk FROM dw.dim_qualite", "flag", "flag", new string[] { "qualite_sk" }, i4, false);
    IDTSComponentMetaData100 cs = f.Split(f.Out(l3, "Lookup Match Output"), "CSPL Regle de coherence", new string[][] {
      new string[] { "Rejet", "!ISNULL([superficie_ha]) && !ISNULL([production_t]) && [superficie_ha] == 0 && [production_t] > 0" } }, "Valide");
    IDTSComponentMetaData100 dr = f.Derived(f.Out(cs, "Rejet"), "DER Raison du rejet", new object[][] {
      new object[] { "package_name", "@[System::PackageName]", RT.DataType.DT_WSTR, 60, 0, 0 },
      new object[] { "source", "\"FAO production\"", RT.DataType.DT_WSTR, 40, 0, 0 },
      new object[] { "raison", "\"superficie 0 ha mais production > 0\"", RT.DataType.DT_WSTR, 200, 0, 0 },
      new object[] { "ligne", "(DT_NTEXT)((DT_WSTR,10)[area_code] + \";\" + (DT_WSTR,10)[item_code] + \";\" + (DT_WSTR,10)[annee])", RT.DataType.DT_NTEXT, 0, 0, 0 } });
    IDTSComponentMetaData100 rcr = f.RowCount(dr.OutputCollection[0], "RC Rejets", "User::NbRejets");
    f.Dest(rcr.OutputCollection[0], "DST audit_dq_rejets", db, "audit.dq_rejets", null);
    string cond = "ISNULL([rendement_kg_ha]) && !ISNULL([superficie_ha]) && !ISNULL([production_t])";
    IDTSComponentMetaData100 dv = f.Derived(f.Out(cs, "Valide"), "DER Rendement recalcule si absent", new object[][] {
      new object[] { "rendement_calcule", "(" + cond + ") ? ([superficie_ha] > 0) : FALSE", RT.DataType.DT_BOOL, 0, 0, 0 },
      new object[] { "rendement", "(" + cond + ") ? ([superficie_ha] > 0 ? (DT_NUMERIC,12,2)((DT_R8)[production_t] / (DT_R8)[superficie_ha] * 1000) : NULL(DT_NUMERIC,12,2)) : (DT_NUMERIC,12,2)[rendement_kg_ha]", RT.DataType.DT_NUMERIC, 0, 12, 2 } });
    IDTSComponentMetaData100 rco = f.RowCount(dv.OutputCollection[0], "RC Lignes ecrites", "User::NbEcrites");
    f.Dest(rco.OutputCollection[0], "DST dw_fait_production", db, "dw.fait_production", LP.M("annee", "annee_sk", "rendement", "rendement_kg_ha"));

    // --- Prix
    TaskHost thR;
    Flow g = LP.DataFlow(p, "DFT Fait prix", out thR);
    IDTSComponentMetaData100 s2 = g.SqlSource("Source stg_fao_prix", db, "SELECT area_code, item_code, annee, valeur, flag FROM stg.fao_prix");
    IDTSComponentMetaData100 m1 = g.Lookup(s2.OutputCollection[0], "LKP dim_pays", db, "SELECT fao_code, pays_sk FROM dw.dim_pays", "area_code", "fao_code", new string[] { "pays_sk" }, i4, true);
    IDTSComponentMetaData100 m2 = g.Lookup(g.Out(m1, "Lookup Match Output"), "LKP dim_culture", db, "SELECT fao_item_code, culture_sk FROM dw.dim_culture", "item_code", "fao_item_code", new string[] { "culture_sk" }, i4, true);
    IDTSComponentMetaData100 m3 = g.Lookup(g.Out(m2, "Lookup Match Output"), "LKP dim_qualite (facultatif)", db, "SELECT flag, qualite_sk FROM dw.dim_qualite", "flag", "flag", new string[] { "qualite_sk" }, i4, false);
    g.Dest(g.Out(m3, "Lookup Match Output"), "DST dw_fait_prix", db, "dw.fait_prix", LP.M("annee", "annee_sk", "valeur", "prix_usd_t"));

    // --- Terres : pivot des 3 mesures
    TaskHost thT;
    Flow h = LP.DataFlow(p, "DFT Fait terres", out thT);
    IDTSComponentMetaData100 s3 = h.SqlSource("Source pivot stg_fao_terres", db,
      "SELECT area_code, annee,\n" +
      "  MAX(CASE WHEN item_code = 6620 AND element_code = 5110 THEN valeur END) AS terres_cultivees_kha,\n" +
      "  MAX(CASE WHEN item_code = 6690 AND element_code = 5110 THEN valeur END) AS terres_irriguees_kha,\n" +
      "  MAX(CASE WHEN item_code = 6690 AND element_code = 7252 THEN valeur END) AS part_irriguee_pct\n" +
      "FROM stg.fao_terres GROUP BY area_code, annee");
    IDTSComponentMetaData100 t1 = h.Lookup(s3.OutputCollection[0], "LKP dim_pays", db, "SELECT fao_code, pays_sk FROM dw.dim_pays", "area_code", "fao_code", new string[] { "pays_sk" }, i4, true);
    h.Dest(h.Out(t1, "Lookup Match Output"), "DST dw_fait_terres", db, "dw.fait_terres", LP.M("annee", "annee_sk"));

    // --- Climat mensuel : clé pays par code ISO3, clé mois = année * 100 + mois
    TaskHost thC;
    Flow c = LP.DataFlow(p, "DFT Fait climat mensuel", out thC);
    IDTSComponentMetaData100 s4 = c.SqlSource("Source stg_pluie_mensuelle", db, "SELECT iso3, annee, mois, pluie_mm FROM stg.pluie_mensuelle");
    IDTSComponentMetaData100 k1 = c.Lookup(s4.OutputCollection[0], "LKP dim_pays par iso3", db, "SELECT iso3, pays_sk FROM dw.dim_pays", "iso3", "iso3", new string[] { "pays_sk" }, i4, true);
    IDTSComponentMetaData100 k2 = c.Derived(c.Out(k1, "Lookup Match Output"), "DER Cle du mois", new object[][] {
      new object[] { "mois_sk", "[annee] * 100 + [mois]", I4, 0, 0, 0 } });
    c.Dest(k2.OutputCollection[0], "DST dw_fait_climat_mensuel", db, "dw.fait_climat_mensuel", null);

    // --- Climat de campagne (septembre -> août), agrégat en SQL
    TaskHost camp = LP.Sql(p.Executables, db, "SQL Agreger la pluie par campagne",
      "WITH c AS (\n" +
      "  SELECT f.pays_sk, m.annee_campagne AS annee_sk, SUM(f.pluie_mm) AS pluie_mm, COUNT(*) AS nb_mois\n" +
      "  FROM dw.fait_climat_mensuel f JOIN dw.dim_mois m ON m.mois_sk = f.mois_sk\n" +
      "  GROUP BY f.pays_sk, m.annee_campagne\n" +
      "), ok AS (\n" +
      "  SELECT *, AVG(pluie_mm) OVER (PARTITION BY pays_sk) AS moyenne\n" +
      "  FROM c WHERE nb_mois = 12 AND annee_sk BETWEEN 2000 AND 2023\n" +
      ")\n" +
      "INSERT INTO dw.fait_climat_campagne (pays_sk, annee_sk, pluie_mm, anomalie_pct, classe)\n" +
      "SELECT pays_sk, annee_sk, pluie_mm, (pluie_mm - moyenne) / moyenne * 100,\n" +
      "       CASE WHEN (pluie_mm - moyenne) / moyenne * 100 < -20 THEN N'Sèche'\n" +
      "            WHEN (pluie_mm - moyenne) / moyenne * 100 >  20 THEN N'Humide' ELSE N'Normale' END\n" +
      "FROM ok;", null);
    LP.Audit(p, new List<Executable> { vider, thP, thR, thT, thC, camp });
  }

  public const string ExcelMinistere = "20230714-production-vegetale-2010-2022.xlsx";

  public static void P05() {
    Package p = LP.NewPackage("P05_Extract_Ministere", "Excel du ministère de l'Agriculture (Feuil1, 14 690 lignes attendues) -> stg.ministere");
    ConnectionManager db = LP.DbOf(p);
    string file = LP.RawDir + ExcelMinistere;
    ConnectionManager xl = p.Connections.Add("EXCEL");
    xl.Name = "XL Production vegetale";
    xl.ConnectionString = "Provider=Microsoft.ACE.OLEDB.16.0;Data Source=" + file + ";Extended Properties=\"Excel 12.0 XML;HDR=YES\";";
    xl.SetExpression("ExcelFilePath", RawPath(ExcelMinistere));
    TaskHost trunc = LP.Sql(p.Executables, db, "SQL Vider la cible", "TRUNCATE TABLE stg.ministere;", null);
    TaskHost th;
    Flow f = LP.DataFlow(p, "DFT Charger l Excel", out th);
    IDTSComponentMetaData100 src = f.ExcelSource("Source Excel Feuil1", xl, "Feuil1$");
    IDTSComponentMetaData100 rcIn = f.RowCount(src.OutputCollection[0], "RC Lignes lues", "User::NbLues");
    IDTSComponentMetaData100 rcOut = f.RowCount(rcIn.OutputCollection[0], "RC Lignes ecrites", "User::NbEcrites");
    f.Dest(rcOut.OutputCollection[0], "DST stg_ministere", db, "stg.ministere",
      LP.M("Occurrence", "campagne", "Filière", "filiere", "Produit", "produit", "Indicateur", "indicateur", " Valeur", "valeur"));   // l'en-tête du fichier commence par un espace : « Valeur»
    LP.Audit(p, new List<Executable> { trunc, th });
  }

  public static void P08() {
    Package p = LP.NewPackage("P08_Controle_Qualite", "Rapprochement FAO <-> ministère pour le Maroc -> dw.fait_controle_maroc ; écarts > 10 % comptés dans l'audit");
    ConnectionManager db = LP.DbOf(p);
    TaskHost vider = LP.Sql(p.Executables, db, "SQL Vider la cible", "TRUNCATE TABLE dw.fait_controle_maroc;", null);
    TaskHost rap = LP.Sql(p.Executables, db, "SQL Rapprocher FAO et ministere",
      @"WITH mi AS (
  SELECT r.fao_item_code, CAST(RIGHT(s.campagne, 4) AS INT) AS annee, SUM(s.valeur) AS prod_min
  FROM stg.ministere s JOIN ref.produit_ministere r ON r.produit_ministere = s.produit
  WHERE s.indicateur = N'Production-T (Tonnes)'
  GROUP BY r.fao_item_code, CAST(RIGHT(s.campagne, 4) AS INT)
)
INSERT INTO dw.fait_controle_maroc (culture_sk, annee_sk, production_fao_t, production_ministere_t, ecart_pct)
SELECT c.culture_sk, mi.annee, f.production_t, mi.prod_min, (mi.prod_min - f.production_t) / NULLIF(f.production_t, 0) * 100
FROM mi
JOIN dw.dim_culture c ON c.fao_item_code = mi.fao_item_code
JOIN dw.dim_pays pa ON pa.iso3 = 'MAR'
JOIN dw.fait_production f ON f.pays_sk = pa.pays_sk AND f.culture_sk = c.culture_sk AND f.annee_sk = mi.annee;", null);
    // Fin d'audit propre à P08 : lignes écrites = rapprochements, « rejetées » = écarts de plus de 10 % (signalés, pas supprimés).
    TaskHost compte = LP.Sql(p.Executables, db, "SQL Compter les ecarts", "SELECT 1",
      "\"UPDATE audit.etl_run SET lignes_lues = (SELECT COUNT(*) FROM stg.ministere), lignes_ecrites = (SELECT COUNT(*) FROM dw.fait_controle_maroc), " +
      "lignes_rejetees = (SELECT COUNT(*) FROM dw.fait_controle_maroc WHERE ABS(ecart_pct) > 10) WHERE run_id = (SELECT MAX(run_id) FROM audit.etl_run WHERE package_name = N'\" + @[System::PackageName] + \"');\"");
    LP.Audit(p, new List<Executable> { vider, rap });
    // la tâche de comptage s'exécute après « SQL Fin audit » (qui a écrit les compteurs à 0)
    Executable fin = null;
    foreach (Executable e in p.Executables) if (((TaskHost)e).Name == "SQL Fin audit") fin = e;
    p.PrecedenceConstraints.Add(fin, compte);
  }

  public static void P00(string[] children) {
    Package p = LP.NewPackage("P00_Master", "Package maître : recharge tout l'entrepôt de zéro, dans l'ordre");
    List<Executable> steps = new List<Executable>();
    foreach (string ch in children) {
      TaskHost th = (TaskHost)p.Executables.Add("STOCK:ExecutePackageTask");
      th.Name = "EPKG " + ch;
      th.Properties["UseProjectReference"].SetValue(th, true);
      th.Properties["PackageName"].SetValue(th, ch + ".dtsx");
      steps.Add(th);
    }
    LP.Audit(p, steps);
  }
}
