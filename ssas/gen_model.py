# Génère model.tmsl.json : modèle Tabular LoteriePluie_SSAS (4 faits, 4 dimensions) sur dw_pluie.
import json
from pathlib import Path
T={'dim_pays':'pays_sk:i fao_code:i iso3:s nom_fr:s region:s','dim_culture':'culture_sk:i fao_item_code:i nom_fr:s famille:s',
'dim_temps':'annee_sk:i annee:i decennie:s campagne:s','dim_qualite':'qualite_sk:i flag:s libelle:s',
'fait_production':'pays_sk:i culture_sk:i annee_sk:i qualite_sk:i superficie_ha:d production_t:d rendement_kg_ha:d rendement_calcule:b',
'fait_prix':'pays_sk:i culture_sk:i annee_sk:i qualite_sk:i prix_usd_t:d','fait_terres':'pays_sk:i annee_sk:i terres_cultivees_kha:d terres_irriguees_kha:d part_irriguee_pct:d',
'fait_climat_campagne':'pays_sk:i annee_sk:i pluie_mm:d anomalie_pct:d classe:s'}
DT={'i':'int64','s':'string','d':'double','b':'boolean'}
KEY={'pays_sk':'dim_pays','culture_sk':'dim_culture','annee_sk':'dim_temps','qualite_sk':'dim_qualite'}
M=[('Production (t)','SUM ( fait_production[production_t] )','#,0'),
('Rendement (kg/ha)','DIVIDE ( [Production (t)], SUM ( fait_production[superficie_ha] ) ) * 1000','#,0'),
('Production N-1 (t)','VAR a = MAX ( dim_temps[annee_sk] ) RETURN CALCULATE ( [Production (t)], REMOVEFILTERS ( dim_temps ), dim_temps[annee_sk] = a - 1 )','#,0'),
('Variation annuelle (%)','DIVIDE ( [Production (t)] - [Production N-1 (t)], [Production N-1 (t)] ) * 100','0.0')]
tables=[];rels=[]
for t,cs in T.items():
    cols=[]
    for x in cs.split():
        n,k=x.split(':'); c={'name':n,'dataType':DT[k],'sourceColumn':n,'summarizeBy':'none'}
        if t.startswith('dim_') and KEY.get(n)==t: c['isKey']=True
        if n.endswith('_sk') and t.startswith('fait_'): c['isHidden']=True; rels.append({'name':f'{t}_{n}','fromTable':t,'fromColumn':n,'toTable':KEY[n],'toColumn':n})
        cols.append(c)
    d={'name':t,'columns':cols,'partitions':[{'name':t,'mode':'import','source':{'type':'query','query':'SELECT '+', '.join(c['name'] for c in cols)+f' FROM dw.{t}','dataSource':'dw_pluie'}}]}
    if t=='fait_production': d['measures']=[{'name':a,'expression':b,'formatString':f} for a,b,f in M]
    if t=='fait_terres': d['measures']=[{'name':'Part irriguée (%)','expression':'AVERAGE ( fait_terres[part_irriguee_pct] )','formatString':'0.0'}]
    H={'dim_pays':('Région - Pays',['region','nom_fr']),'dim_culture':('Famille - Culture',['famille','nom_fr']),'dim_temps':('Décennie - Année',['decennie','annee'])}.get(t)
    if H: d['hierarchies']=[{'name':H[0],'levels':[{'name':c,'ordinal':k,'column':c} for k,c in enumerate(H[1])]}]
    tables.append(d)
db={'createOrReplace':{'object':{'database':'LoteriePluie_SSAS'},'database':{'name':'LoteriePluie_SSAS','compatibilityLevel':1600,'model':{'culture':'fr-FR','dataSources':[{'name':'dw_pluie','connectionString':'Provider=MSOLEDBSQL;Data Source=localhost;Initial Catalog=dw_pluie;Integrated Security=SSPI','impersonationMode':'impersonateServiceAccount'}],'tables':tables,'relationships':rels}}}}
Path(__file__).with_name('model.tmsl.json').write_text(json.dumps(db,ensure_ascii=False,indent=1),encoding='utf-8'); print(len(tables),'tables',len(rels),'relations')
