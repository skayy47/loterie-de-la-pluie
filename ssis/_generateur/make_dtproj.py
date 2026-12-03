"""Crée un projet Visual Studio (SSIS) ouvrable, à partir du .ispac généré.
Sortie : ssis/LoteriePluie_VS/LoteriePluie.dtproj + les 9 packages + Project.params.
Sert à ouvrir les packages dans le concepteur SSIS (flux de contrôle, flux de données) avec les paramètres du projet."""
import base64
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISPAC = ROOT / "LoteriePluie" / "LoteriePluie.ispac"
OUT = ROOT / "LoteriePluie_VS"
OUT.mkdir(exist_ok=True)

z = zipfile.ZipFile(ISPAC)
for n in z.namelist():
    if n.endswith(".dtsx") or n == "Project.params":
        (OUT / n).write_bytes(z.read(n))
manifest_bytes = z.read("@Project.manifest")
manifest = manifest_bytes.decode("utf-8-sig")
# <State> = infos « contrôle de source » (comme un vrai .dtproj), PAS le manifeste
_sci = ('<SourceControlInfo xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\r\n  <Enabled>false</Enabled>\r\n'
        '  <ProjectName></ProjectName>\r\n  <AuxPath></AuxPath>\r\n  <LocalPath></LocalPath>\r\n'
        '  <Provider></Provider>\r\n</SourceControlInfo>')
state = base64.b64encode(_sci.encode("utf-8")).decode()

dtproj = f"""<?xml version="1.0" encoding="utf-8"?>
<Project xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <DeploymentModel>Project</DeploymentModel>
  <ProductVersion>17.0.1000.7</ProductVersion>
  <SchemaVersion>9.0.1.0</SchemaVersion>
  <State>$base64${state}</State>
  <Database>
    <Name>LoteriePluie.database</Name>
    <FullPath>LoteriePluie.database</FullPath>
  </Database>
  <DataSources />
  <DataSourceViews />
  <DeploymentModelSpecificContent>
    <Manifest>
{manifest}
    </Manifest>
  </DeploymentModelSpecificContent>
  <ControlFlowParts />
  <Miscellaneous />
  <Configurations>
    <Configuration>
      <Name>Development</Name>
      <Options>
        <OutputPath>bin</OutputPath>
        <ConnectionMappings />
        <ConnectionProviderMappings />
        <ConnectionSecurityMappings />
        <DatabaseStorageLocations />
        <TargetServerVersion>SQLServer2025</TargetServerVersion>
        <ParameterConfigurationValues />
      </Options>
    </Configuration>
  </Configurations>
</Project>
"""
(OUT / "LoteriePluie.dtproj").write_text(dtproj, encoding="utf-8")
(OUT / "LoteriePluie.database").write_text(
    '<Database xmlns="http://schemas.microsoft.com/analysisservices/2003/engine"><ID>LoteriePluie</ID><Name>LoteriePluie</Name></Database>',
    encoding="utf-8")
print("projet écrit :", OUT, sorted(p.name for p in OUT.iterdir()))


