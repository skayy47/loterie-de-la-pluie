// Générateur des packages SSIS du projet « La loterie de la pluie ».
// Construit les mêmes packages que ceux qu'on dessinerait dans Visual Studio (même patron partout),
// via le modèle objet SSIS (Microsoft.SqlServer.ManagedDTS 17 = SQL Server 2025).
using System;
using System.Collections.Generic;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.SqlServer.Dts.Runtime;
using Microsoft.SqlServer.Dts.Pipeline.Wrapper;
using RT = Microsoft.SqlServer.Dts.Runtime.Wrapper;

public class Col {
  public string Name; public RT.DataType Type; public int Width; public int Prec; public int Scale;
  public Col(string n, RT.DataType t, int w, int p, int s) { Name = n; Type = t; Width = w; Prec = p; Scale = s; }
  public static Col S(string n, int w) { return new Col(n, RT.DataType.DT_STR, w, 0, 0); }
  public static Col I(string n) { return new Col(n, RT.DataType.DT_I4, 0, 0, 0); }
  public static Col N(string n, int p, int s) { return new Col(n, RT.DataType.DT_NUMERIC, 0, p, s); }
}

public class Flow {
  public MainPipe Pipe; public Application App; public Package Pkg;
  Dictionary<int, CManagedComponentWrapper> w = new Dictionary<int, CManagedComponentWrapper>();
  public Flow(Application app, Package pkg, MainPipe pipe) { App = app; Pkg = pkg; Pipe = pipe; }

  string Cls(string name, string fb) {
    foreach (PipelineComponentInfo i in App.PipelineComponentInfos) if (i.Name == name) return i.CreationName;
    return fb;
  }
  public CManagedComponentWrapper W(IDTSComponentMetaData100 c) { return w[c.ID]; }
  public IDTSComponentMetaData100 Comp(string info, string fb, string name) {
    IDTSComponentMetaData100 c = Pipe.ComponentMetaDataCollection.New();
    c.ComponentClassID = Cls(info, fb);
    CManagedComponentWrapper x = c.Instantiate();
    x.ProvideComponentProperties();
    c.Name = name;
    w[c.ID] = x;
    return c;
  }
  void Conn(IDTSComponentMetaData100 c, ConnectionManager cm) {
    c.RuntimeConnectionCollection[0].ConnectionManagerID = cm.ID;
    c.RuntimeConnectionCollection[0].ConnectionManager = DtsConvert.GetExtendedInterface(cm);
  }
  void Reinit(IDTSComponentMetaData100 c) { CManagedComponentWrapper x = W(c); x.AcquireConnections(null); x.ReinitializeMetaData(); x.ReleaseConnections(); }
  public void Link(IDTSOutput100 o, IDTSComponentMetaData100 to) {
    Pipe.PathCollection.New().AttachPathAndPropagateNotifications(o, to.InputCollection[0]);
  }

  // Colonnes de l'entrée en lecture, puis remplace [nom] par #lineage pour la propriété Expression.
  string Lineage(IDTSComponentMetaData100 c, string friendly) {
    IDTSInput100 inp = c.InputCollection[0];
    IDTSVirtualInput100 vin = inp.GetVirtualInput();
    Dictionary<string, int> map = new Dictionary<string, int>();
    foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection) map[vc.Name] = vc.LineageID;
    return Regex.Replace(friendly, @"(?<!@)\[([^\]]+)\]", m => {
      string n = m.Groups[1].Value;
      if (!map.ContainsKey(n)) return m.Value;
      bool used = false;
      foreach (IDTSInputColumn100 ic in inp.InputColumnCollection) if (ic.LineageID == map[n]) used = true;
      if (!used) W(c).SetUsageType(inp.ID, vin, map[n], DTSUsageType.UT_READONLY);
      return "#" + map[n];
    });
  }

  public IDTSComponentMetaData100 FlatSource(string name, ConnectionManager ff) {
    IDTSComponentMetaData100 c = Comp("Flat File Source", "Microsoft.FlatFileSource", name);
    Conn(c, ff);
    W(c).SetComponentProperty("RetainNulls", true);
    Reinit(c);
    return c;
  }
  public IDTSComponentMetaData100 ExcelSource(string name, ConnectionManager xl, string sheet) {
    IDTSComponentMetaData100 c = Comp("Excel Source", "Microsoft.ExcelSource", name);
    Conn(c, xl);
    W(c).SetComponentProperty("AccessMode", 0);
    W(c).SetComponentProperty("OpenRowset", sheet);
    Reinit(c);
    return c;
  }
  public IDTSComponentMetaData100 SqlSource(string name, ConnectionManager db, string sql) {
    IDTSComponentMetaData100 c = Comp("OLE DB Source", "Microsoft.OLEDBSource", name);
    Conn(c, db);
    W(c).SetComponentProperty("AccessMode", 2);
    W(c).SetComponentProperty("SqlCommand", sql);
    Reinit(c);
    return c;
  }
  public IDTSComponentMetaData100 RowCount(IDTSOutput100 from, string name, string variable) {
    IDTSComponentMetaData100 c = Comp("Row Count", "Microsoft.RowCount", name);
    Link(from, c);
    W(c).SetComponentProperty("VariableName", variable);
    return c;
  }
  // Fractionnement conditionnel : chaque sortie = (nom, expression) ; renvoie le composant.
  public IDTSComponentMetaData100 Split(IDTSOutput100 from, string name, string[][] outputs, string defaultName) {
    IDTSComponentMetaData100 c = Comp("Conditional Split", "Microsoft.ConditionalSplit", name);
    Link(from, c);
    CManagedComponentWrapper x = W(c);
    int order = 0;
    IDTSOutput100 def = null;
    foreach (IDTSOutput100 oo in c.OutputCollection) if (!oo.IsErrorOut) def = oo;
    int defId = def.ID;
    foreach (string[] o in outputs) {
      IDTSOutput100 no = x.InsertOutput(DTSInsertPlacement.IP_BEFORE, def.ID);
      no.Name = o[0];
      string step = "EvaluationOrder";
      try {
        x.SetOutputProperty(no.ID, "EvaluationOrder", order++);
        step = "Expression"; string lin = Lineage(c, o[1]);
        x.SetOutputProperty(no.ID, "Expression", lin);
        step = "FriendlyExpression"; x.SetOutputProperty(no.ID, "FriendlyExpression", o[1]);
      } catch (Exception e) { throw new Exception(name + " / " + step + " : " + e.Message + " | " + o[1]); }
    }
    foreach (IDTSOutput100 oo in c.OutputCollection) if (oo.ID == defId) oo.Name = defaultName;
    return c;
  }
  public IDTSOutput100 Out(IDTSComponentMetaData100 c, string name) {
    foreach (IDTSOutput100 o in c.OutputCollection) if (o.Name == name) return o;
    throw new Exception("sortie introuvable : " + name + " dans " + c.Name);
  }
  // Recherche (Lookup) en cache complet. redirect = true : les lignes sans correspondance partent
  // sur la sortie « No Match » (non branchée = filtrées) ; false = ignorer l'échec (colonne NULL).
  public IDTSComponentMetaData100 Lookup(IDTSOutput100 from, string name, ConnectionManager db, string sql,
                                          string inCol, string refCol, string[] returns, RT.DataType[] types, bool redirect) {
    IDTSComponentMetaData100 c = Comp("Lookup", "Microsoft.Lookup", name);
    Conn(c, db);
    Link(from, c);
    CManagedComponentWrapper x = W(c);
    string st = "props";
    try {
    x.SetComponentProperty("SqlCommand", sql);
    x.SetComponentProperty("CacheType", 0);
    x.SetComponentProperty("NoMatchBehavior", redirect ? 1 : 0);
    st = "reinit"; Reinit(c);
    IDTSInput100 inp = c.InputCollection[0];
    IDTSVirtualInput100 vin = inp.GetVirtualInput();
    IDTSInputColumn100 ic = x.SetUsageType(inp.ID, vin, vin.VirtualInputColumnCollection[inCol].LineageID, DTSUsageType.UT_READONLY);
    st = "join"; x.SetInputColumnProperty(inp.ID, ic.ID, "JoinToReferenceColumn", refCol);
    IDTSOutput100 match = c.OutputCollection[0];
    for (int i = 0; i < returns.Length; i++) {
      IDTSOutputColumn100 oc = x.InsertOutputColumnAt(match.ID, i, returns[i], "");
      st = "copy " + returns[i]; x.SetOutputColumnProperty(match.ID, oc.ID, "CopyFromReferenceColumn", returns[i]);
    }
    } catch (Exception e) {
      string meta = ""; try { meta = (string)c.CustomPropertyCollection["ReferenceMetadataXml"].Value; } catch {}
      string intype = ""; try { IDTSVirtualInputColumn100 v = c.InputCollection[0].GetVirtualInput().VirtualInputColumnCollection[inCol]; intype = v.DataType + " cp" + v.CodePage; } catch (Exception e2) { intype = "col? " + e2.Message; }
      throw new Exception(name + " / " + st + " : " + e.Message + " | input " + inCol + "=" + intype + " | ref " + meta);
    }
    return c;
  }
  // Conversion de données : texte non Unicode (UTF-8) -> Unicode (NVARCHAR), colonne suffixée _u.
  public IDTSComponentMetaData100 ToUnicode(IDTSOutput100 from, string name, string[] cols, int[] widths) {
    IDTSComponentMetaData100 c = Comp("Data Conversion", "Microsoft.DataConvert", name);
    Link(from, c);
    CManagedComponentWrapper x = W(c);
    IDTSInput100 inp = c.InputCollection[0];
    IDTSVirtualInput100 vin = inp.GetVirtualInput();
    for (int i = 0; i < cols.Length; i++) {
      IDTSInputColumn100 ic = x.SetUsageType(inp.ID, vin, vin.VirtualInputColumnCollection[cols[i]].LineageID, DTSUsageType.UT_READONLY);
      IDTSOutputColumn100 oc = x.InsertOutputColumnAt(c.OutputCollection[0].ID, i, cols[i] + "_u", "");
      x.SetOutputColumnDataTypeProperties(c.OutputCollection[0].ID, oc.ID, RT.DataType.DT_WSTR, widths[i], 0, 0, 0);
      oc.CustomPropertyCollection["SourceInputColumnLineageID"].Value = ic.LineageID;
    }
    return c;
  }
  // Colonne dérivée : (nom, expression, type, longueur, précision, échelle).
  public IDTSComponentMetaData100 Derived(IDTSOutput100 from, string name, object[][] cols) {
    IDTSComponentMetaData100 c = Comp("Derived Column", "Microsoft.DerivedColumn", name);
    Link(from, c);
    CManagedComponentWrapper x = W(c);
    IDTSOutput100 o = null;
    foreach (IDTSOutput100 oo in c.OutputCollection) if (!oo.IsErrorOut) o = oo;
    for (int i = 0; i < cols.Length; i++) {
      object[] d = cols[i];
      IDTSOutputColumn100 oc = x.InsertOutputColumnAt(o.ID, i, (string)d[0], "");
      x.SetOutputColumnDataTypeProperties(o.ID, oc.ID, (RT.DataType)d[2], (int)d[3], (int)d[4], (int)d[5], 0);
      string fr = (string)d[1];
      x.SetOutputColumnProperty(o.ID, oc.ID, "Expression", Lineage(c, fr));
      x.SetOutputColumnProperty(o.ID, oc.ID, "FriendlyExpression", fr);
    }
    return c;
  }
  // Destination OLE DB en chargement rapide. rename : colonne du flux -> colonne de la table ;
  // les autres colonnes sont reliées par nom identique.
  public IDTSComponentMetaData100 Dest(IDTSOutput100 from, string name, ConnectionManager db, string table, Dictionary<string, string> rename) {
    IDTSComponentMetaData100 c = Comp("OLE DB Destination", "Microsoft.OLEDBDestination", name);
    Conn(c, db);
    CManagedComponentWrapper x = W(c);
    x.SetComponentProperty("AccessMode", 3);
    x.SetComponentProperty("OpenRowset", table);
    Link(from, c);
    // Texte UTF-8 venu d'un CSV (page de codes 65001) : la destination doit le savoir, sinon conflit 65001 / 1252.
    foreach (IDTSVirtualInputColumn100 vc in c.InputCollection[0].GetVirtualInput().VirtualInputColumnCollection)
      if (vc.CodePage == 65001) { x.SetComponentProperty("AlwaysUseDefaultCodePage", true); x.SetComponentProperty("DefaultCodePage", 65001); break; }
    Reinit(c);
    IDTSInput100 inp = c.InputCollection[0];
    IDTSVirtualInput100 vin = inp.GetVirtualInput();
    HashSet<string> done = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    List<KeyValuePair<IDTSVirtualInputColumn100, string>> pairs = new List<KeyValuePair<IDTSVirtualInputColumn100, string>>();
    foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection)
      if (rename != null && rename.ContainsKey(vc.Name)) { pairs.Add(new KeyValuePair<IDTSVirtualInputColumn100, string>(vc, rename[vc.Name])); done.Add(rename[vc.Name]); }
    foreach (IDTSVirtualInputColumn100 vc in vin.VirtualInputColumnCollection) {
      if (rename != null && rename.ContainsKey(vc.Name)) continue;
      if (done.Contains(vc.Name)) continue;
      bool exists = false;
      foreach (IDTSExternalMetadataColumn100 e in inp.ExternalMetadataColumnCollection) if (string.Equals(e.Name, vc.Name, StringComparison.OrdinalIgnoreCase)) exists = true;
      if (exists) { pairs.Add(new KeyValuePair<IDTSVirtualInputColumn100, string>(vc, vc.Name)); done.Add(vc.Name); }
    }
    foreach (KeyValuePair<IDTSVirtualInputColumn100, string> p in pairs) {
      IDTSExternalMetadataColumn100 ext = null;
      foreach (IDTSExternalMetadataColumn100 e in inp.ExternalMetadataColumnCollection) if (string.Equals(e.Name, p.Value, StringComparison.OrdinalIgnoreCase)) ext = e;
      if (ext == null) throw new Exception(name + " : colonne cible absente " + p.Value);
      IDTSInputColumn100 ic = x.SetUsageType(inp.ID, vin, p.Key.LineageID, DTSUsageType.UT_READONLY);
      x.MapInputColumn(inp.ID, ic.ID, ext.ID);
    }
    return c;
  }
}

public static class LP {
  public static Application App = new Application();
  public static string Db = "Data Source=localhost;Initial Catalog=dw_pluie;Provider=MSOLEDBSQL19.1;Integrated Security=SSPI;Use Encryption for Data=Optional;Application Name=LoteriePluie;";
  public static Project Proj;
  public static string RawDir;

  public static Package NewPackage(string name, string desc) {
    Package p = new Package();
    p.Name = name; p.Description = desc;
    p.ProtectionLevel = DTSProtectionLevel.DontSaveSensitive;
    Proj.PackageItems.Add(p, name + ".dtsx");
    p = Proj.PackageItems[name + ".dtsx"].Package;
    foreach (string v in new string[] { "NbLues", "NbEcrites", "NbRejets" }) p.Variables.Add(v, false, "User", 0);
    ConnectionManager db = p.Connections.Add("OLEDB");
    db.Name = "CM_dw_pluie"; db.ConnectionString = Db;
    return p;
  }
  public static ConnectionManager DbOf(Package p) { return p.Connections["CM_dw_pluie"]; }

  public static TaskHost Sql(Executables ex, ConnectionManager db, string name, string sql, string expr) {
    TaskHost th = (TaskHost)ex.Add("STOCK:SQLTask");
    th.Name = name;
    th.Properties["Connection"].SetValue(th, db.ID);
    th.Properties["SqlStatementSource"].SetValue(th, sql);
    if (expr != null) th.SetExpression("SqlStatementSource", expr);
    return th;
  }
  public static TaskHost Process(Package p, string name, string argsExpr) {
    TaskHost th = (TaskHost)p.Executables.Add("STOCK:ExecuteProcessTask");
    th.Name = name;
    th.Properties["Executable"].SetValue(th, @"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe");
    th.SetExpression("Arguments", argsExpr);
    // Fenêtre cachée : dans le catalogue SSISDB le package tourne sans bureau interactif.
    th.Properties["WindowStyle"].SetValue(th, System.Diagnostics.ProcessWindowStyle.Hidden);
    th.Properties["TimeOut"].SetValue(th, 600);
    return th;
  }
  public static Flow DataFlow(Package p, string name, out TaskHost th) {
    th = (TaskHost)p.Executables.Add("STOCK:PipelineTask");
    th.Name = name;
    return new Flow(App, p, (MainPipe)th.InnerObject);
  }
  public static void Chain(Package p, params Executable[] steps) {
    for (int i = 1; i < steps.Length; i++) p.PrecedenceConstraints.Add(steps[i - 1], steps[i]);
  }

  const string RunWhere = "WHERE run_id = (SELECT MAX(run_id) FROM audit.etl_run WHERE package_name = N'\" + @[System::PackageName] + \"')";
  // Patron commun : Début (audit) -> [étapes] -> Fin (audit) ; OnError -> statut ECHEC.
  public static void Audit(Package p, List<Executable> steps) {
    ConnectionManager db = DbOf(p);
    TaskHost debut = Sql(p.Executables, db, "SQL Debut audit", "SELECT 1",
      "\"INSERT INTO audit.etl_run(package_name) VALUES (N'\" + @[System::PackageName] + \"');\"");
    TaskHost fin = Sql(p.Executables, db, "SQL Fin audit", "SELECT 1",
      "\"UPDATE audit.etl_run SET fin = SYSDATETIME(), lignes_lues = \" + (DT_WSTR,20)@[User::NbLues] + \", lignes_ecrites = \" + (DT_WSTR,20)@[User::NbEcrites] + \", lignes_rejetees = \" + (DT_WSTR,20)@[User::NbRejets] + \", statut = N'OK' " + RunWhere + ";\"");
    List<Executable> all = new List<Executable>();
    all.Add(debut); all.AddRange(steps); all.Add(fin);
    Chain(p, all.ToArray());
    DtsEventHandler eh = (DtsEventHandler)p.EventHandlers.Add("OnError");
    Sql(eh.Executables, db, "SQL Echec audit", "SELECT 1",
      "\"UPDATE audit.etl_run SET fin = SYSDATETIME(), statut = N'ECHEC' " + RunWhere + ";\"");
  }

  public static ConnectionManager FlatFile(Package p, string name, string pathExpr, Col[] cols, bool header) {
    ConnectionManager ff = p.Connections.Add("FLATFILE");
    ff.Name = name;
    ff.Properties["Format"].SetValue(ff, "Delimited");
    ff.Properties["ColumnNamesInFirstDataRow"].SetValue(ff, header);
    ff.Properties["CodePage"].SetValue(ff, 65001);
    ff.Properties["Unicode"].SetValue(ff, false);
    ff.Properties["HeaderRowDelimiter"].SetValue(ff, "\r\n");
    ff.Properties["TextQualifier"].SetValue(ff, "\"");
    ff.SetExpression("ConnectionString", pathExpr);
    RT.IDTSConnectionManagerFlatFile100 f = (RT.IDTSConnectionManagerFlatFile100)ff.InnerObject;
    for (int i = 0; i < cols.Length; i++) {
      RT.IDTSConnectionManagerFlatFileColumn100 c = f.Columns.Add();
      c.ColumnType = "Delimited";
      c.ColumnDelimiter = i == cols.Length - 1 ? "\r\n" : ",";
      c.TextQualified = true;
      c.DataType = cols[i].Type;
      if (cols[i].Type == RT.DataType.DT_STR) c.MaximumWidth = cols[i].Width;
      if (cols[i].Type == RT.DataType.DT_NUMERIC) { c.DataPrecision = cols[i].Prec; c.DataScale = cols[i].Scale; }
      ((RT.IDTSName100)c).Name = cols[i].Name;
    }
    return ff;
  }
  public static Dictionary<string, string> M(params string[] kv) {
    Dictionary<string, string> d = new Dictionary<string, string>();
    for (int i = 0; i < kv.Length; i += 2) d[kv[i]] = kv[i + 1];
    return d;
  }
  public static string Errors(Package p) {
    StringBuilder sb = new StringBuilder();
    foreach (DtsError e in p.Errors) sb.Append("\n  ERR " + e.Source + " : " + e.Description);
    return sb.ToString();
  }
  public static string Run(string name) {
    Package p = Proj.PackageItems[name + ".dtsx"].Package;
    DateTime t0 = DateTime.Now;
    DTSExecResult r = p.Execute();
    return name + " -> " + r + " en " + (int)(DateTime.Now - t0).TotalSeconds + " s ; lues=" + p.Variables["User::NbLues"].Value +
      " ecrites=" + p.Variables["User::NbEcrites"].Value + " rejets=" + p.Variables["User::NbRejets"].Value + Errors(p);
  }
}
