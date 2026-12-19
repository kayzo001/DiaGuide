from pathlib import Path
import json,re,collections
C=collections.Counter
R=json.loads(Path('data/v3/candidates.json').read_text(encoding='utf8'))
O={c['chunk_id']:c for c in map(json.loads,open('data/v2/step3_chunks/chunks.jsonl',encoding='utf8'))}
N={c['chunk_id']:c for c in map(json.loads,open('data/v3/chunks.jsonl',encoding='utf8'))}

import csv,hashlib,unicodedata,html
from functools import lru_cache
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
finger=sha('data/v3/candidates.json')
if finger!='5014dad518653c5f91d6ee0c5e302fdde2bdccd70593fcf70279ac02027a6814':
    raise ValueError('Ordered candidate list changed. Reconcile manual decisions first.')
if (sha('data/v2/step3_chunks/chunks.jsonl')!='447f9f12ba835aa124f4c1e008556c6896043ddf71deffd8dc67d88e32e5c994' or
        sha('data/v3/chunks.jsonl')!='0d0a5f1ae34973da66fb1f0ef1e03096daac2b59fe65405221f4ca49278b3416'):
    raise ValueError('Source text changed. Recheck the reviewed excerpts before regeneration.')
def norm(t):
    s=unicodedata.normalize('NFKD',html.unescape(t.lower()).replace('œ','oe'))
    s=''.join(ch for ch in s if not unicodedata.combining(ch))
    return ' '.join(re.findall(r'\w+',re.sub('<[^>]{1,50}>',' ',s)))
def clean(t):
    return ' '.join(re.sub(r'<br\s*/?>',' ',t).replace('**','').split())
texts={k:clean(c['texte']) for k,c in {**O,**N}.items()}
words={k:norm(s) for k,s in texts.items()}
def aliases(group):
    items=group.split('|')
    for item in items:
        lookup[norm(item)]=sorted(set(map(norm,items)),key=len,reverse=True)
lookup={}
for group in [
'type 1 diabetes|type 1 diabetes mellitus|diabète de type 1|diabète type 1|dt1|t1dm|t1d',
'type 2 diabetes|type 2 diabetes mellitus|type 2 diabetes mellitus (t2dm)|diabète de type 2|diabète type 2|dt2|t2dm|t2d',
'diabète|diabetes|diabetes mellitus','gestational diabetes|diabète gestationnel|gestational diabetes mellitus|gdm',
'hypoglycemia|hypoglycaemia|hypoglycémie|hypoglycémies|low blood glucose|low blood sugar',
'hyperglycemia|hyperglycaemia|hyperglycémie|high blood glucose|high blood sugar',
'dka|diabetic ketoacidosis|acidocetose diabetique','glycémie|blood glucose|blood sugar|glycaemia|glycemia',
'insulin|insuline','metformin|metformine','A1C|HbA1C|A1C test','OGTT|oral glucose tolerance test|oral glucose tolerance test (ogtt)|hgpo',
'CGM|continuous glucose monitoring|continuous glucose monitoring (CGM)','sulphonylureas|sulfonylureas|sulfonylurées',
'SGLT2 inhibitors|sglt-2 inhibitors|inhibiteurs des sglt-2','fasting plasma glucose|fasting plasma glucose (fpg)|fasting plasma glucose (fpg) test|fpg|glycémie à jeun|glicémie à jeun',
'ckd|chronic kidney disease|chronic kidney disease (ckd)|maladie rénale chronique','prediabetes|prédiabète']:
    aliases(group)
@lru_cache(None)
def pattern(s):
    token=norm(s)
    forms=lookup.get(token,[token])
    return re.compile(r'\b(?:'+'|'.join(map(re.escape,forms))+r')\b')
def spans(k,r):
    return [[m for m in pattern(r[col]).finditer(words[k])] for col in ('s','t')]
def evaluate(k,r):
    a,b=spans(k,r)
    if not (a and b):return (1 if a else 0,1 if b else 0,0,0)
    d,x,y=min((max(0,max(x.start(),y.start())-min(x.end(),y.end())),x.start(),y.start()) for x in a for y in b)
    return (1,1,d,(x+y)//2)
def snippet(k,r,anchor=''):
    a,b=spans(k,r)
    _,_,_,mid=evaluate(k,r)
    if anchor:mid=words[k].find(norm(anchor))+len(norm(anchor))//2
    elif not (a and b):mid=(a or b)[0].start() if a or b else 0
    s=texts[k]
    m=round(mid*len(s)/max(1,len(words[k])))
    start=max(0,m-256)
    return ('…' if start else '')+s[start:start+565]+('…' if start+565<len(s) else '')
def grams(k):
    tokens=words[k].split()
    return set(zip(tokens,tokens[1:],tokens[2:],tokens[3:]))
G={k:grams(k) for k in words}
def match(k,r):
    a,b,d,_=evaluate(k,r)
    same=[(len(G[k]&G[x]),x) for x in r['ids'] if O[x]['metadata']['doc_id']==N[k]['metadata']['doc_id']]
    overlap,old=max(same,default=(0,''))
    return (a+b, a, -d if a and b else 0,overlap,old,k)
manual={}
def pin(ids,doc,anchor,note):
    for i in ids:
        manual[i]=(doc,anchor,note)
pin([6],'NIDDK_INSULIN_EN','If you have type 1 diabetes, you must take insulin','Indication explicite dans le texte. Vérifier la portée de la formulation.')
pin([16],'NIDDK_INSULIN_EN','Many people with type 2 diabetes need to take diabetes medicines as well','Option possible pour une partie des patients. Ne pas généraliser.')
pin([17],'NIDDK_INSULIN_EN','If you have gestational diabetes','Grossesse et conditions de prescription à confirmer.')
pin([50,78,268,269],'OMS_DIABETE_FR','Certaines personnes atteintes de diabète de type 2 devront prendre des médicaments','Liste d’options pour certains patients, sans ordre de prescription.')
pin([118,243],'OMS_DIABETES_EN','type 2 diabetes will need to take medicines','Liste d’options pour certains patients. Vérifier la classe et la population.')
pin([180],'NIDDK_INSULIN_EN','Most people with type 2 diabetes start with metformin pills','Exemple de traitement dans le texte. Ni exclusivité ni recommandation individuelle.')
pin([56,58,60],'HAS_PARCOURS_DT2_2025','symptômes de diabète (polyurie, polydipsie, amaigrissement)','Symptômes cités ensemble dans un contexte diagnostique. Aucun signe isolé ne suffit.')
pin([251,252,253,254,255],'OMS_DIABETE_FR','Les symptômes du diabète comprennent','Liste de symptômes généraux. Ne pas en déduire un type de diabète.')
pin([256],'OMS_DIABETE_FR','le diabète peut causer des lésions vasculaires','Possibilité de lésions, sans certitude individuelle.')
pin([258,259,260],'OMS_DIABETE_FR','Les personnes diabétiques risquent davantage','Risque accru. Préférer une relation de risque plutôt qu’une conséquence certaine.')
pin([214,215,216,217],'NIDDK_MANAGING','Symptoms of diabetic ketoacidosis include','Signes cités ensemble. Un médecin doit décider des conditions de déclenchement. Aucun ajout automatique aux alertes.')
pin([211,227],'NIDDK_TESTS_EN','feeling thirsty and having to urinate more often','Symptômes possibles dans un contexte de type 1. Non spécifiques.')
pin([226],'NIDDK_SYMPTOMS','people with type 1 diabetes may also have an unexplained weight loss','Symptôme possible. Préserver le caractère non systématique.')
pin([99,100],'NIDDK_A1C_EN','The A1C test can be used to diagnose type 2 diabetes and prediabetes','Utilisation mentionnée. Préciser les limites, la confirmation et les populations exclues.')
pin([105],'NIDDK_A1C_EN','fasting plasma glucose (FPG) test and the OGTT to diagnose type 2 diabetes','Vérifier les conditions et la confirmation. Aucune règle de seuil générée.')
pin([106],'NIDDK_TESTS_EN','random plasma glucose test to diagnose diabetes when you have symptoms','Conserver la condition de symptômes et les conditions du test.')
pin([136,137,138],'NIDDK_TESTS_EN','helps doctors detect type 2 diabetes, prediabetes, and gestational diabetes','Distinguer les protocoles selon la population et la grossesse.')
pin([236],'NIDDK_TESTS_EN','certain autoantibodies to see if your diabetes is type 1','Sert à préciser le type. Reformuler comme aide à la classification.')
pin([3],'NIDDK_HYPO_EN','Low blood glucose levels can be a side effect of insulin','Le texte décrit une possibilité. Remplacer la causalité systématique par un risque contextualisé.')
pin([119,157],'NIDDK_HYPO_EN','Two types of diabetes pills can cause low blood glucose','Risque possible. Clarifier la classe, le contexte et les traitements associés.')
pin([532,533],'ADA_SOC26_S9','Glucocorticoids (including prednisone and dexamethasone)','Vérifier le contexte, la dose et la durée. Éviter une causalité certaine.')
pin([71],'ADA_SOC26_S9','Metformin use is also associated with increased risk of vitamin B12 deficiency','Association à un risque. Préciser la durée et la surveillance.')
pin([610],'HAS_PARCOURS_DT2_2025','après une charge orale de 75 g de glucose','Le terme isolé est incomplet. Retenir le protocole de mesure, pas la charge seule.')
cases={}
def issue(ids,why):
    for i in ids:cases[i]=why
issue([5],'Comparaison de profils pendant le Ramadan. Elle ne prouve pas que l’insuline provoque une hyperglycémie.')
issue([31,32,33],'Le contexte concerne le secours en cas d’hypoglycémie. Ne pas transformer en traitement de fond du diabète.')
issue([72],'Le passage distingue aggravation de symptômes et apparition d’une neuropathie. Revoir le prédicat causal.')
issue([98],'Le passage distingue diabète préexistant et dépistage du diabète gestationnel. Ne pas retenir ce lien direct.')
issue([102],'Test de dépistage et éventuel test de confirmation distinct. Remplacer le prédicat diagnostique après revue.')
issue([151,153],'Les sections sur infarctus et AVC sont voisines. Vérifier le titre de chaque liste de symptômes.')
issue([168,209,210,347,348,349,350,353,354,208,423,706,705,795,796,760,205,721,752,949,1007],'La surveillance du glucose ne documente pas à elle seule le diagnostic proposé. Séparer suivi et diagnostic.')
issue([179],'Le tableau ADA ne documente pas ce risque en monothérapie. Distinguer traitement isolé, associations et colonnes du tableau.')
issue([183,304],'Une liste de motifs d’orientation juxtapose médicaments et suspicion de type 1. Ne pas en déduire cette indication.')
issue([190],'Le passage NIDDK parle de perte de poids possible. Le gain attribué à cette classe n’est pas étayé par cet extrait.')
issue([219,220,221,223,224,225],'La liste s’applique à plusieurs types de diabète. Rattacher au diabète en général, sans spécificité de type 1.')
issue([228,394,396,398,399],'Le texte décrit une crise hyperglycémique puis aborde l’acidocétose. Confirmer la spécificité pour cette urgence.')
issue([367,436,438,440,442],'Une étude chez des personnes de type 1 ne suffit pas à établir une indication. Vérifier le statut, la population et les risques.')
issue([377],'Le sens « diminue » n’est pas justifié par un passage sur la correction de l’hypoglycémie. Ne pas inverser automatiquement.')
issue([435],'Résultat d’essai dans une population particulière. Ne pas généraliser le surcroît de risque.')
issue([700,728],'Horaire d’un repas dans une discussion de traitement. Aucun examen diagnostique identifié.')
issue([526,812,813],'Le Ramadan décrit le contexte de l’étude, pas une maladie traitée.')
issue([657,658,659,660,686,687],'Le chaussage ou l’orthèse n’est pas un aliment. L’effet glycémique proposé est hors schéma.')
issue([120,121,122,123,125,126],'Une liste de portions alimentaires ne démontre pas une baisse systématique de glycémie pour chaque aliment.')
issue([34,88,90,101],'Distinguer mesure glycémique et identification du type 1. La seule mention de ce test ne suffit pas.')
issue([150,204,271,272,333,335,336,953,954,955,956,957,968,977,979,980],'Vérifier la cible réelle du traitement associé. La présence du diabète dans le contexte ne suffit pas.')

issue([113,114],'Une proposition de composition du repas ne prouve pas une baisse de glycémie provoquée par chaque aliment.')
issue([158,164,165,166,167],'Facteur situationnel dans une discussion sur la glycémie basse. Conserver les conditions et les traitements. Ce n’est pas une relation aliment-effet simple.')
issue([261,262,263,273,544,548,983,984],'Vérifier le rôle de facteur de risque ou de comorbidité avant de parler de symptôme.')
issue([394,396,398,399,228,295],'Le contexte de crise hyperglycémique ne suffit pas à préciser le type d’urgence. Faire vérifier la spécificité.')
issue([402],'Distinguer un facteur déclenchant d’un signe clinique.')
issue([420,421,422,419],'Lettre isolée dans un schéma thérapeutique. Résoudre la légende avant d’attribuer un effet.')
issue([104,139],'Doublon terminologique probable de DG-0136. Conserver la preuve et vérifier le protocole avant fusion.')
issue([35,36],'Comparer aux formulations DG-0099 et DG-0100. Une valeur et un examen ne sont pas interchangeables.')
issue([917],'Vérifier l’écriture « glycémie à jeun », le prélèvement et les conditions du test avant rapprochement.')
issue([45,48,52,75],'Vérifier le terme traduit, le type et la population avant tout rapprochement avec une indication déjà référencée.')
# Original entity labels were shared across extractions. Only adjust evidenced roles in the review projection.
roles={56:('sl','Symptome'),259:('sl','Complication'),260:('sl','Complication')}
schema={'COMPLIQUE':('Complication','TypeDiabete'),'TRAITE':('Medicament','TypeDiabete'),
 'PROVOQUE':('Medicament','EffetIndesirable'),'DIAGNOSTIQUE':('Examen','TypeDiabete'),
 'INFLUENCE':('Aliment','Glycemie'),'SIGNE_DE':('Symptome','TypeDiabete')}
diag={26,34,35,36,85,86,88,89,90,97,98,99,100,101,102,103,104,105,106,107,108,136,137,138,139,202,203,212,235,236,296,297,319,320,321,322,351,352,400,441,573,576,577,610,616,641,642,667,668,670,791,917}
nonfood={23,39,40,93,127,132,133,140,143,145,146,147,148,149,158,164,165,166,167,170,194,195,196,197,198,230,232,233,241,274,281,282,324,344,371,373,390,391,392,397,443,454,529,543,547,555,557,564,583,624,638,639,657,658,659,660,671,684,686,687,691,692,699,716,718,719,720,732,735,736,753,766,798,866,890,898,910,915,916,923,924,950,963,964,965,966,995}
not_complication={237,238,239,595,596,597,598,599,606,607,611,666,672,677,741,742,743,938}
not_symptom={161,160,159,163,134,231,242,325,530,554,674,675,693,733,734,749}
irrelevant={'type of treatment','traitements','diagnostic du diabete','ramadan','jeune','diabetique age','insulinotherapie','insuline','diabetique','type diabete','nouveau-ne','pancreas et islets','csii','mdi (basal bolus) with analogue insulin','ill'}
notdrug=re.compile(r'education|therapie de soutien|tele(surveillance|sante)|chirurgie|artificial pancreas|insulin pen|pump|transplant|glucose suspend|glucose meter|automated insulin delivery|guideline|^guidance$|^communication$|^cgms$|^csii$|^mdi\b|regimen|^traitement$|^prep$|dafne|adapt medications|dose reduction|arret du tabagisme')
prompts={'TRAITE':'Vérifier indication, population, conditions et statut réglementaire. Un traitement associé ou étudié ne suffit pas.',
 'PROVOQUE':'Distinguer risque possible, comparaison entre groupes, traitement combiné et causalité. Examiner les négations.',
 'COMPLIQUE':'Distinguer complication, comorbidité et simple facteur de risque. Confirmer le type de diabète.',
 'SIGNE_DE':'Confirmer le signe, la maladie et sa spécificité. Aucune activation d’alerte sur ce seul lien.',
 'INFLUENCE':'Vérifier le sens, la portion et le délai. Un aliment cité dans une liste ne suffit pas.',
 'DIAGNOSTIQUE':'Séparer diagnostic, dépistage, mesure de suivi et classification. Examiner population et confirmation.'}
def triage(i,r):
    if i in cases:return cases[i]
    if r['t'] in irrelevant:return 'Cible hors catégorie ou trop vague. Revoir le contexte et le concept cible.'
    if r['typ']=='DIAGNOSTIQUE' and i not in diag:return 'Le terme ne démontre pas un examen identifiant ce type de diabète. Revoir le suivi, la comorbidité ou le contexte.'
    if i in nonfood:return 'Le sujet représente une situation, un dispositif ou un concept trop général pour le rôle Aliment.'
    if i in not_complication:return 'Population, organe ou facteur de contexte à la place d’une complication précise.'
    if i in not_symptom:return 'Circonstance ou terme trop général pour décrire un signe spécifique.'
    if r['typ'] in ('TRAITE','PROVOQUE') and notdrug.search(r['s']):return 'Un dispositif, un programme ou un schéma de soins ne doit pas être assimilé à une molécule.'
    return ''
def validrole(r):
    return (r['sl'],r['tl'])==schema[r['typ']] or (r['typ'],r['sl'],r['tl'])==('SIGNE_DE','Symptome','Urgence')
def equivalent(x):
    return lookup.get(norm(x),[norm(x)])[0]
def key(r):
    return r['typ'],equivalent(r['s']),equivalent(r['t']),r['sens']
def build():
    out=[]
    groups=collections.defaultdict(list)
    for i,r in enumerate(R,1):groups[key(r)].append(i)
    for i,r in enumerate(R,1):
        assert r['ids'] and r['chunks'] and all(k in O for k in r['ids']) and all(k in N for k in r['chunks'])
        assert set(N[k]['metadata']['doc_id'] for k in r['chunks']) <= set(O[k]['metadata']['doc_id'] for k in r['ids'])
        old2=[k for k in r['ids'] if all(spans(k,r))]
        new2=[k for k in r['chunks'] if all(spans(k,r))]
        candidates=sorted([match(k,r) for k in r['chunks']],reverse=True)
        _,_,_,overlap,old,k=candidates[0]
        reason=triage(i,r)
        ctx=prompts[r['typ']]
        anchor=''
        if i in manual:
            doc,anchor,reason=manual[i]
            def fit(key):return words[key].find(norm(anchor))>=0 and all(spans(key,r))
            old=next(x for x in r['ids'] if x.startswith(doc+'_chunk') and fit(x))
            k=next(x for x in r['chunks'] if x.startswith(doc+'_v3') and fit(x))
            status='MEDECIN'
        elif reason:status='ECART'
        elif not validrole(r):
            status='SCHEMA'
            reason='Rôles extraits incompatibles avec le schéma. Vérifier les catégories des deux entités.'
        elif not old2 or not new2 or not any(all(spans(x,r)) and len(G[x]&G[y])>=3 for x in old2 for y in new2 if O[x]['metadata']['doc_id']==N[y]['metadata']['doc_id']):
            status='SOURCE'
            reason='Lien non localisé dans une paire de passages concordants. Rechercher une autre formulation ou une source plus précise.'
        else:
            status='CONTEXTE'
            reason='Les deux concepts apparaissent dans le texte. Le sens de la relation reste à établir.'
            _,_,_,overlap,old,k=max((len(G[x]&G[y]),-evaluate(y,r)[2],0,len(G[x]&G[y]),x,y) for x in old2 for y in new2 if O[x]['metadata']['doc_id']==N[y]['metadata']['doc_id'])
        if i not in manual and status!='CONTEXTE' and old2:
            old=max(old2,key=lambda z:len(G[z]&G[k]))
            if O[old]['metadata']['doc_id']!=N[k]['metadata']['doc_id']:old=candidates[0][-2]
        oldtext=snippet(old,r,anchor)
        text=snippet(k,r,anchor)
        note=''
        corrected=dict(r)
        if i in roles:
            part,new=roles[i]
            note=r[part]+' → '+new
            corrected[part]=new
        evidence=validrole(corrected) and status=='MEDECIN'
        if status=='MEDECIN' and not evidence:
            note='Revoir le schéma avant import. Ne pas transformer une complication en règle d’urgence.'
        risk=bool(re.search(r'dka|ketoacidos|acidocetos|coma|hypogly|gestation|pregnan|type 1|t1dm|enceinte|neonatal|nouveau.ne',r['s']+' '+r['t'])) or r['typ']=='PROVOQUE'
        meta=N[k]['metadata']
        out.append(dict(id=f'DG-{i:04}',s=r['s'],t=r['t'],subject=r['sn'],target=r['tn'],type=r['typ'],direction=r['sens'] or '',sl=r['sl'],tl=r['tl'],schema=validrole(r),status=status,priority='P1' if risk else 'P2',reason=reason,question=ctx,fix=note,eligible=evidence,doc=meta['doc_id'],url=meta['url'],section=meta['section'],legacy=old,chunk=k,legacy_excerpt=oldtext,excerpt=text,anchor=anchor,old_matches=old2,new_matches=new2,all_old=r['ids'],all_new=r['chunks'],related=[f'DG-{j:04}' for j in groups[key(r)] if j!=i],approved=False))
    assert len(out)==1012 and len({(x['s'],x['type'],x['t']) for x in out})==1012
    return out
def deeper():
    pin([62,63,64,65,67,68,536,537],'HAS_DT2_RECO','Le DT2 conduit à des complications microvasculaires','Énumération explicite de la HAS. Valider le lien comme complication possible du DT2, sans prédiction individuelle.')
    def ada(i,phrase,note):pin([i],'ADA_SOC26_S9',phrase,note)
    ada(14,'Individuals with cystic fibrosis–related diabetes should be treated with insulin therapy','Limiter au diabète lié à la mucoviscidose. Distinguer indication et choix du dispositif.')
    ada(15,'Individuals with pancreatic diabetes may require early insulin initiation','Possibilité conditionnelle, sans automatisme de traitement précoce.')
    ada(70,'have been associated with lactic acidosis','Association rare en situation d’accumulation. Faire préciser le contexte rénal et la différence entre association et causalité.')
    ada(103,'OGTT is the preferred and most accurate method for diagnosis','Diagnostic après transplantation. Préciser le moment du test et les conditions de confirmation.')
    ada(177,'GI side effects: mitigate with slow dose titration','Effets digestifs possibles dans la ligne metformine. Relire le tableau original.')
    ada(178,'Potential for vitamin B12 deficiency','Risque possible. Comparer à DG-0071 avant toute fusion multilingue.')
    pin([356],'ADA_SOC26_S6','medications that cause hypoglycemia (e.g., insulin and insulin secretagogues)','Risque lié à la classe. Refuser une formulation systématique.')
    pin([83],'HAS_PARCOURS_DT2_2025','exposent à un risque accru d’acidocétose','Risque rare et conditionnel. Valider le vocabulaire du risque avant toute activation.')
    pin([193],'NIDDK_INSULIN_EN','These medicines, known as glucagonlike peptide-1','Sous-section diabète de type 2. Conserver la précision sur la voie injectable et la distinction avec l’insuline.')
    pin([570],'MSPS_RBP_DT2_2013','La prévention des épisodes d’hypoglycémie iatrogène','Risque évoqué dans un paragraphe de prévention. Confirmer avec une référence marocaine actualisée.')
    pin([670],'HAS_PARCOURS_DT2_2025','il convient de prescrire un test d’hyperglycémie par voie orale','Distinguer protocole gestationnel, population à risque et confirmation. Vérifier le terme et les conditions.')

    pin([314],'WHO_HEARTS_D_EN','occurring particularly in patients receiving sulfonylurea or insulin','Risque iatrogène décrit dans le paragraphe sur l’hypoglycémie. Comparer à DG-0119.')
    ada(313,'people with type 2 diabetes and severe hyperglycemia can also be effectively treated with a sulfonylurea','Population limitée et niveau de preuve à préciser. Comparer à DG-0118.')
    ada(361,'combination therapy with a GLP-1 RA, including a dual GIP and GLP-1 RA','Adultes DT2 sous insuline. Conserver la condition de traitement combiné. Refuser si le graphe perd cette restriction.')

def second_pass():
    first=build()
    deeper()
    rows=build()
    decisions={}
    def flag(ids,why,category='ECARTER'):
        for i in ids:
            decisions[i]=(category,why)
    flag([69,179],'Négation explicite dans le passage sur la metformine. Supprimer le lien causal positif de cette extraction, sans extrapoler aux associations.')
    flag([843],'Le groupe étudié ne rapporte aucun événement dans ce passage. Ne pas transformer ce résultat en effet indésirable démontré.')
    flag([844],'Fréquence plus faible sur un critère composite. La comparaison ne démontre pas un effet causal.')
    flag([1012],'Antibioprophylaxie et réduction de l’attente sont deux mesures distinctes. Le texte ne relie pas causalement l’amoxicilline à l’hypoglycémie.')
    flag([151,153],'Le passage concerne l’angor ou les signes d’infarctus. La mention voisine de l’AVC ne suffit pas à lui attribuer ce signe.')
    flag([457],'Exemple de médicament dont l’absorption peut être modifiée, hors indication du DT2.')
    flag([612,613],'Interférence possible avec la mesure HbA1c. Supprimer la relation de complication déduite de cette liste.')
    flag([905,906],'Événements de greffe rapportés dans une étude sur le jeûne. L’attribution au DT1 est injustifiée.')
    flag([994],'Le passage porte sur l’utilité de la recherche échographique. Il ne démontre pas ce lien de complication.')
    flag([1008],'Contre-indication et surveillance à la décroissance des corticoïdes. Ne pas attribuer les événements aux biguanides.')
    flag([191,192],'Changement de section vers les effets généraux des traitements. Ne pas attribuer toute la liste à la classe précédente.')
    flag([222,280],'Contexte du jeûne ou du traitement étudié. Aucune spécificité démontrée pour le DT2.')
    flag([393,395],'Le texte attribue les manifestations à l’hyperglycémie. Revoir la cible clinique avant toute utilisation.','REFORMULER')
    flag([31,32,33],'Distinguer le traitement de secours de l’hypoglycémie du traitement de fond du diabète. Revoir la cible et les conditions.','REFORMULER')
    flag([759,959,960,961,962],'Cible proposée → hypoglycémie, signes dysautonomiques. Vérifier la section XIII-1 et la portée clinique. Aucune alerte automatique.','REFORMULER')
    flag([219,220,221,223,224,225],'Cible proposée → diabète sans sous-type. La liste NIDDK concerne tous les types. Vérifier les doublons avant réextraction.','REFORMULER')
    flag([261,262,263],'Relation proposée → facteur de risque du DT2. Le passage OMS décrit des facteurs contributifs, pas des symptômes.','REFORMULER')
    flag([200,201],'Objet du contrôle → atteinte rénale chez une personne diabétique. Corriger la cible, puis préciser quels tests sont pertinents.','REFORMULER')
    flag([102,667,668],'Représenter le dépistage et la population concernée séparément de la confirmation diagnostique.','REFORMULER')
    flag([72],'Le texte parle d’aggravation de symptômes neuropathiques. Conserver la nuance et le contexte de la vitamine B12.','REFORMULER')
    flag([13,312,315],'Restreindre aux sous-types génétiques décrits et distinguer traitement associé et recours ultérieur.','REFORMULER')
    flag([185,338,364],'Hyperglycémie induite par inhibiteur de PI3K. Corriger la catégorie cible et conserver les limites propres à chaque médicament.','REFORMULER')
    flag([401,444],'Situation ou stade précis. Le lien TRAITE perd les conditions de sélection ou la notion de retard de progression.','REFORMULER')
    flag([381,382],'Distinguer délai de réponse glycémique, sécrétion d’insuline et variation directe de glycémie.','REFORMULER')
    flag([169,377,758],'Le passage concerne la correction d’une hypoglycémie. Retirer toute direction inconditionnelle. Examiner ces trois formulations ensemble.','REFORMULER')
    flag([245,707],'Comorbidité dans un tableau de cohortes. Ne pas déduire une complication causée par le diabète.')
    flag([130,237,238,239,608,695],'Organe ou catégorie générale. Identifier une lésion précise avant de proposer une complication.')
    flag([901,902,953,954,955,956,957,968,271,272,150,204],'Ne pas transformer un traitement concomitant en indication antidiabétique. Retrouver la pathologie effectivement traitée.','REFORMULER')
    flag([326,327,328,649,650,283],'Examen ophtalmologique de suivi. Écarter la déduction du type de diabète à partir du bilan oculaire.')
    flag([331,332,737,738,739,740,971,972],'Paramètre de fonction ou de surveillance rénale. Ne permet pas ici de classer le diabète.')
    flag([168,205,206,207,208,209,210,348,349,350,353,354,423,574,575,640,646,647,705,706,721,752,760,790,795,796,909,949],'Surveillance glycémique ou dispositif de mesure. Retirer le lien de diagnostic déduit du suivi.')
    flag([700,728,731,750,884],'Repas, pratique ou calendrier de jeûne. Aucun acte diagnostique identifiable.')
    flag([172,174,175,176,374,411,413,414,424,426,788,789,797,825,827],'Dispositif ou système de délivrance. Retirer du schéma médicament → maladie.')
    flag([657,658,659,660,686,687],'Chaussage ou orthèse. Relation aliment → glycémie exclue.')
    flag([10,37,47,53,54,55,79,81,91,187,526,812,813],'Cible incohérente avec la relation. Retirer le triplet et conserver le passage pour une nouvelle extraction.')
    flag([159,160,161,162,163],'Le jeûne seul ne représente ici ni un signe ni un test diagnostique complet.')
    for old,x,r,i in zip(first,rows,R,range(1,1013)):
        if old['status'] not in ('ECART','CONTEXTE'):continue
        x['initial']=old['status']
        # Inspect every linked passage. Local signals are navigation aids only.
        checks=[]
        for k in r['ids']+r['chunks']:
            subj,obj,dist,mid=evaluate(k,r)
            window=words[k][max(0,mid-210):mid+210] if subj and obj else ''
            cues=[label for label,rx in [
                ('négation',r'\b(no|not|never|aucun|aucune|pas|sans)\b'),
                ('comparaison',r'\b(lower|versus|compared|vs|reduced|reduction|inferieur|moins)\b'),
                ('condition',r'\b(if|may|should|consider|si|peut|risque|risk)\b'),
                ('suivi',r'\b(monitoring|surveillance|screening|depistage|suivi)\b'),
                ('étude',r'\b(trial|study|cohort|etude|groupe|group)\b')] if re.search(rx,window)]
            checks.append([k,subj,obj,dist if subj and obj else None,cues])
        x['checks']=checks
        x['signals']=', '.join(sorted({c for z in checks for c in z[4]}))
        if x['eligible']:
            x['action']='AVIS'
            continue
        if i in decisions:
            x['status'],x['fix']=decisions[i]
            x['reason']=x['fix']
            x['fix']=''
        elif i in nonfood and i not in {166,392,555,624,699,735,910,923,924}:
            x['status']='ECARTER'
            x['reason']='Sujet hors classe Aliment pour le schéma actuel. Retirer la projection nutritionnelle et conserver le contexte initial.'
        elif x['status']=='CONTEXTE':
            if x['type']=='PROVOQUE' and ('comparaison' in x['signals'] or 'négation' in x['signals']):
                x['reason']='Vérifier la négation et le groupe comparateur dans les passages liés. Une différence de fréquence ne prouve pas une causalité.'
            elif x['doc']=='IDF_RAMADAN_2021':
                x['reason']='Vérifier si la relation est limitée au jeûne du Ramadan, à une cohorte ou à une adaptation de traitement. Conserver ces limites.'
            elif x['type']=='TRAITE':
                x['reason']='Localiser une indication explicite dans la section et distinguer le traitement étudié de la simple présence du diabète.'
            elif x['type']=='COMPLIQUE':
                x['reason']='Vérifier si le passage attribue la complication au sous-type précis ou décrit une affection associée.'
        x['action']=x['status']
    assert sum('checks' in x for x in rows)==789
    return rows


def corrected(rows):
    selected={i:x for i,x in enumerate(rows,1) if x['status'] in ('REFORMULER','SCHEMA')}
    seen=set()
    def put(ids,phrase,sl,rel,target,tl,note,review=True):
        for i in ids:
            x=selected[i]
            assert i not in seen
            seen.add(i)
            def find(keys):
                return [k for k in keys if k.startswith(x['doc']+'_') and norm(phrase) in words[k]]
            a,b=find(x['all_old']),find(x['all_new'])
            if not b:raise ValueError((i,phrase,'missing'))
            if not a:
                a=[k for k in O if k.startswith(x['doc']+'_') and norm(phrase) in words[k]]
                assert len(a)==1,(i,a)
            k=b[0]
            old=a[0] if a else x['legacy']
            subject=x['subject']
            x['prior_status']=x['status']
            x['previous_reason']=x['reason']
            x['previous_chunk']=x['chunk']
            x['previous_legacy']=x['legacy']
            x['status']='PROPOSITION' if review else 'RETIRE'
            x['priority']='P1' if i in critical else x['priority']
            x['revision']=dict(subject=subject,sl=sl,relation=rel,target=target,tl=tl,scope=note,
                               anchor=phrase,paired=bool(a),source=k,reference=old)
            x['fix']=f'{subject} [{sl}] → {rel} → {target} [{tl}]' if review else f'Lien retiré · {sl} / {tl}'
            x['reason']=note
            x['question']=('Confirmer les deux catégories, la cible et les limites. Reformuler ou refuser si une condition est perdue.' if review else 'Conserver la trace. Exiger une autre preuve avant réouverture.')
            x.update(chunk=k,legacy=old if old in x['all_old'] else x['legacy'],excerpt=snippet(k,R[i-1],phrase),legacy_excerpt=snippet(old,R[i-1],phrase),section=N[k]['metadata']['section'],url=N[k]['metadata']['url'])
            assert not x['eligible'] and not x['approved']
    def drop(ids,phrase,sl,tl,note):put(ids,phrase,sl,'','',''+tl,note,False)
    critical={19,20,22,26,27,28,31,32,33,152,154,155,169,212,345,377,400,401,444,573,667,668,758,759,959,960,961,962,967}
    # 50 reformulations
    put([13],'may ultimately require insulin therapy','Medicament','RECOURS_POSSIBLE','MODY lié à HNF1A ou HNF4A','SousTypeDiabete','Recours ultérieur possible dans les formes génétiques décrites.')
    put([312],'low-dose sulfonylurea therapy','ClasseMedicamenteuse','OPTION_POUR','MODY lié à HNF1A ou HNF4A','SousTypeDiabete','Limiter aux formes citées et vérifier les conditions de prescription.')
    put([315],'addition of a DPP-4 inhibitor','ClasseMedicamenteuse','AJOUT_ETUDIE','MODY lié à HNF1A','SousTypeDiabete','Ajout à un sulfamide dans la population décrite. Bénéfice potentiel.')
    put([31,32],'Glucagon should be prescribed','Medicament','SECOURS_A_PREVOIR','hypoglycémie','EvenementGlycemique','Disponibilité du traitement de secours chez les personnes sous insuline ou à risque élevé. Même passage pour les deux hypothèses.')
    put([33],'prescribed glucagon','Medicament','SECOURS_A_PREVOIR','hypoglycémie','EvenementGlycemique','Accès au traitement de secours pour la population à risque décrite. Rapprocher de DG-0031.')
    put([72],'worsening of symptoms of neuropathy','Medicament','ASSOCIATION_POSSIBLE','aggravation de symptômes neuropathiques','Manifestation','Conserver le contexte de déficit en B12 et distinguer aggravation et apparition.')
    put([102],'glucose screening test','Examen','DEPISTE','diabète gestationnel','TypeDiabete','Dépistage pendant la grossesse. Vérifier la suite du protocole de confirmation.')
    put([150],'Statins can reduce the risk','ClasseMedicamenteuse','PEUT_REDUIRE_RISQUE','événements cardiovasculaires','Evenement','Prévention cardiovasculaire dans la population diabétique décrite.')
    drop([271],'statines','ClasseMedicamenteuse','TypeDiabete','Sous-groupe rénal et limite de bénéfice rapportée. Ne pas déduire une indication antidiabétique.')
    put([272],'statines pour réduire le risque','ClasseMedicamenteuse','PREVENTION_POSSIBLE','complications','Complication','Portée générale du texte OMS. Préciser le type de complication avant tout usage.')
    put([169],'breaks down the sugars and starches','Nutriment','DIGESTION_LIBERE','glucose','Metabolite','Le passage porte sur les sucres et amidons digestibles. Retirer la direction uniforme de la glycémie.')
    for i,phrase,note in [(185,'first-line oral agent to treat PI3K','Option orale présentée en première intention dans cette section spécialisée.'),(338,'Pioglitazone is also an option','Option décrite avec limite de délai d’action.'),(364,'SGLT2 inhibitors have also shown efficacy','Efficacité rapportée avec mise en garde sur l’acidocétose. Avis spécialisé requis.')]:
        put([i],phrase,'ClasseMedicamenteuse' if i==364 else 'Medicament','OPTION_DECRITE','hyperglycémie sous inhibiteur de PI3K','EffetIndesirable',note)
    put([200,201],'urine tests to check for diabetic kidney disease','Examen','PARTICIPE_AU_BILAN','atteinte rénale diabétique','Complication','Bilan rénal avec examens sanguins et urinaires. Regrouper les deux occurrences après avis.')
    put([204],'ACE inhibitors are recommended','ClasseMedicamenteuse','VISE_CONTROLE','pression artérielle','ParametreClinique','Vérifier le tableau original dont la mise en page interrompt la phrase.')
    put([219,220,221,223,224,225],'Common symptoms of diabetes include','Symptome','SIGNE_POSSIBLE','diabète','Maladie','La liste concerne plusieurs types. Aucun diagnostic ni sous-type ne se déduit du signe isolé.')
    put([261,262,263],'facteurs qui contribuent','FacteurRisque','FACTEUR_RISQUE_DE','diabète de type 2','TypeDiabete','Facteur contributif selon l’OMS. Distinguer risque et signe clinique.')
    put([377],'treat hypoglycemia with fast-acting carbohydrates','Aliment','CORRECTION_DE','hypoglycémie','EvenementGlycemique','Suppression du sens « diminue ». Le passage décrit une intervention conditionnelle, sans règle de dose.')
    put([758],'when breaking the fast because of hypoglycaemia','Aliment','CORRECTION_DE','hypoglycémie','EvenementGlycemique','Contexte de rupture du jeûne du Ramadan. Conserver les critères et limites hors du triplet simple.')
    put([381],'Added fat may slow','Nutriment','PEUT_RETARDER_ET_PROLONGER','réponse glycémique aiguë','Processus','Effet temporel possible. Aucune variation uniforme postulée.')
    put([382],'Dietary protein intake may increase','Nutriment','PEUT_STIMULER','sécrétion d’insuline','Processus','Ne pas en déduire une stratégie de correction de l’hypoglycémie.')
    put([393,395],'symptoms of hyperglycemia','Symptome','SIGNE_POSSIBLE','hyperglycémie','EvenementGlycemique','Le texte nomme l’hyperglycémie sans attribuer une spécificité au DT2.')
    put([401,20],'individuals may treat mild DKA','Medicament','OPTION_SOUS_CONDITIONS','acidocétose diabétique légère','Complication','Insuline sous-cutanée. Critères de sélection, surveillance et recours urgent à valider ensemble. Aucune instruction autonome.')
    put([444],'delay of the progression from stage 2','Medicament','PEUT_RETARDER','progression du DT1 du stade 2 au stade 3','Evolution','Contexte réglementaire américain de la source. Vérifier indication, éligibilité et pays.')
    put([667],'Au premier trimestre de grossesse','Examen','DEPISTE','diabète gestationnel','TypeDiabete','Protocole de début de grossesse. Vérifier les critères de risque et distinguer un DT2 préexistant.')
    put([668],'Chez les femmes à risque de DT2','Examen','DEPISTE','diabète de type 2','TypeDiabete','Bilan préconceptionnel ciblé chez les femmes à risque. Ne pas généraliser.')
    put([759,959,960,961,962],'Les signes dysautonomiques','Symptome','SIGNE_POSSIBLE','hypoglycémie','EvenementGlycemique','Section XIII-1 du référentiel marocain de 2013. Vérifier l’actualité et la non-spécificité. Aucun déclenchement automatique.')
    drop([901,902],'diuretics antihypertensives','ClasseMedicamenteuse','Maladie','Liste de traitements à réévaluer durant le jeûne. Aucun lien direct de traitement du diabète.')
    put([953,968],'micro ou macroalbuminurie','ClasseMedicamenteuse','OPTION_DANS_CONTEXTE','albuminurie chez la personne diabétique','SituationClinique','Référence de 2013. Vérifier indication, pression artérielle, fonction rénale et exclusion de grossesse.')
    put([954],'Fénofibrate en cas','Medicament','OPTION_POUR','hypertriglycéridémie sévère','TroubleLipidique','Référence de 2013. Vérifier les causes secondaires et l’actualité de la recommandation.')
    put([955,956,957],'Ezétimide et résines','Medicament','OPTION_HYPOLIPEMIANTE','dyslipidémie','TroubleLipidique','Contexte d’intolérance ou de réponse insuffisante aux statines. Référence de 2013 à actualiser.')
    # Category conflicts. Preserve contextual roles separately from shared nodes.
    for i,phrase in [(2,'symptoms of hypoglycaemia'),(38,'rechercher une hypoglycémie'),(94,'hypoglycémies')]:
        drop([i],phrase,'EvenementGlycemique','Maladie','Épisode à rechercher ou surveiller. Le passage ne justifie pas ce signe spécifique de diabète.')
    put([4],'insulin will need to make treatment adjustments to reduce the risk of hypoglycaemia','Medicament','RISQUE_ASSOCIE','hypoglycémie','EffetIndesirable','Contexte d’adaptation des traitements au Ramadan. Rapprocher de DG-0003 sans généralisation.')
    put([19],'administration of insulin','Medicament','PRISE_EN_CHARGE_HOSPITALIERE','acidocétose diabétique','Complication','Paragraphe commun aux urgences hyperglycémiques. Aucune consigne de traitement autonome.')
    put([22],'ketones in your blood','Biomarqueur','IMPLIQUE_DANS','acidocétose diabétique','Complication','Le passage décrit une accumulation de cétones et une acidification. Une détection isolée ne définit pas une alerte.')
    put([26],'blood ketone meter','Dispositif','MESURE','cétonémie','ParametreBiologique','Outil de mesure des cétones. Distinguer surveillance et diagnostic.')
    for i,a,sl in [(27,'Insulin therapy','Traitement'),(28,'IV fluids','Traitement')]:
        put([i],a,sl,'COMPOSANTE_PRISE_EN_CHARGE','acidocétose diabétique','Complication','Prise en charge sous surveillance médicale. Vérifier le cadre et la formulation avec le médecin.')
    put([57],'symptômes de diabète','Symptome','SIGNE_POSSIBLE','diabète','Maladie','Polyurie citée parmi les signes généraux. Doublon probable de DG-0056.')
    for i in [85,86,89]:
        drop([i],'HbA1c','ParametreBiologique','TypeDiabete','Valeur biologique ou objectif thérapeutique dans ce passage. La procédure diagnostique ne peut être déduite de cette mention.')
    drop([128,129],'ketoacidosis','Complication','TypeDiabete','Prévention ou motif d’orientation. Ce passage ne rattache pas la complication au sous-type extrait.')
    for i,a in [(152,'early symptom of a heart attack'),(154,'indigestion or nausea'),(155,'indigestion or nausea')]:
        put([i],a,'Symptome','SIGNE_POSSIBLE','infarctus du myocarde','EvenementCardiovasculaire','Signe possible dans le passage NIDDK. Ne pas dériver une règle de triage du lien isolé.')
    drop([182],'Metformin','Medicament','EvenementGlycemique','Sommaire de chapitre sur le jeûne. Aucune indication autonome démontrée.')
    put([186],'hyperglycemia secondary to mTOR','Medicament','OPTION_DECRITE','hyperglycémie sous inhibiteur de mTOR','EffetIndesirable','Sous-population oncologique. Distinguer du mécanisme PI3K et vérifier les recommandations spécialisées.')
    for i,a in [(212,'Checking urine for ketones'),(400,'tools for ketone measurement')]:
        put([i],a,'Examen','RECHERCHE','cétones urinaires' if i==212 else 'cétones sanguines ou urinaires','Biomarqueur','Recherche en contexte de risque d’acidocétose. Un résultat isolé ne suffit pas pour cette relation diagnostique.')
    for i,a in [(240,'findings related to hyperglycaemia'),(250,'hypoglycémie hyperglycémie'),(291,'hyperglycemia due to chemotherapy'),(292,'when hyperglycemia is severe'),(754,'detect postprandial hyperglycaemia')]:
        drop([i],a,'EvenementGlycemique','Maladie','Paramètre ou événement étudié dans un contexte particulier. Aucune démonstration du sous-type par cette mesure.')
    for i,a in [(270,'tension artérielle'),(641,'glycémie capillaire'),(642,'glycémie capillaire'),(573,'surveillance glycémique')]:
        drop([i],a,'ParametreClinique' if i==270 else 'MesureBiologique','Complication' if i==573 else 'Maladie','Mesure de suivi ou objectif de contrôle. Retirer la conclusion de complication ou de diagnostic.')
    put([337],'Pioglitazone is also an option','Medicament','OPTION_DECRITE','hyperglycémie sous inhibiteur de PI3K','EffetIndesirable','Même contexte que DG-0338. Ne pas étendre à toute hyperglycémie.')
    put([345],'cause déclenchante infection','Affection','DECLENCHEUR_POSSIBLE','coma hyperosmolaire','Complication','Le passage classe l’infection parmi les causes déclenchantes. Vérifier la terminologie actuelle.')
    for i,a in [(301,'Gliclazide'),(308,'glibenclamide'),(430,'liraglutide'),(465,'glimepiride'),(477,'canagliflozin'),(499,'insulin glargine'),(525,'lispro'),(808,'bolus insulin'),(822,'premixed insulin twice daily'),(838,'insulin SU and other agents'),(845,'lower on vildagliptin')]:
        drop([i],a,'SchemaTherapeutique' if i in (808,822) else ('ClasseMedicamenteuse' if i==838 else 'Medicament'),'EvenementGlycemique','Hypoglycémie étudiée pendant le Ramadan. Comparaison, association de traitements ou ajustement. Ne pas attribuer l’événement à une seule molécule.')
    drop([476],'Canagliflozin','Medicament','EvenementIndesirable','Le tableau compare des événements liés à l’hydratation. Vérifier le critère exact avant toute attribution causale.')
    put([835],'SUs are associated with a higher risk','ClasseMedicamenteuse','RISQUE_ASSOCIE','hypoglycémie','EffetIndesirable','Contexte du Ramadan et variation selon la molécule. Comparer à DG-0314.')
    drop([489],'HF or CKD','MaladieRenale','TypeDiabete','La maladie rénale chronique est une comorbidité guidant le choix du traitement dans ce passage.')
    for i,a in [(561,'aGLP1'),(589,'iSGLT2i')]:
        put([i],a,'ClasseMedicamenteuse','OPTION_A_EVALUER','DT2 avec maladie cardiovasculaire avérée','SituationClinique','Sélection du traitement chez les personnes ayant cette comorbidité. Vérifier indication et niveau de preuve.')
    for i in (590,591):
        drop([i],'dysfonction systolique ou diastolique','AnomalieFonctionnelle','MaladieCardiovasculaire','Critère de sélection thérapeutique. Le lien de complication n’est pas établi par la mention.')
    drop([604],'Pied diabétique','Complication','TypeDiabete','Sommaire et numéros de page. Rechercher le paragraphe clinique complet.')
    put([664],'sepsis infarctus du myocarde','EvenementCardiovasculaire','CAUSE_A_RECHERCHER','urgence hyperglycémique','SituationClinique','La source évoque une recherche de cause. Le lien de complication initial est retiré.')
    drop([669],'macrosomie','SituationObstetricale','TypeDiabete','Facteur pris en compte dans la décision obstétricale, sans preuve de causalité dans ce passage.')
    put([673],'dyslipidémie tabagisme','FacteurRisque','FACTEUR_RISQUE_DE','maladie cardiovasculaire','Maladie','Le passage porte sur les facteurs cardiovasculaires associés et le suivi postnatal.')
    put([918],'état d’insulinorésistance','Processus','MECANISME_ASSOCIE','diabète de type 2','TypeDiabete','Processus physiopathologique décrit dans le référentiel de 2013. Vérifier la portée exacte du mécanisme.')
    drop([951],'traitement pharmacologique','StrategieTherapeutique','Maladie','Catégorie générale. Ne pas créer une molécule à partir de cette expression.')
    put([967],'Insulinothérapie insuline rapide','Medicament','COMPOSANTE_PRISE_EN_CHARGE','coma hyperosmolaire','Complication','Protocole hospitalier ancien. Exiger un référentiel actualisé avant toute utilisation. Aucune dose ni voie activée.')
    for x in selected.values():
        y=x['revision']
        assert all(norm(y['anchor']) in norm(x[field]) for field in ('excerpt','legacy_excerpt')),x['id']
    assert seen==set(selected),set(selected)-seen
    return rows


def finish_batch(rows):
    batch={i:x for i,x in enumerate(rows,1) if x['status'] in ('ECART','CONTEXTE','SOURCE')}
    assert len(batch)==653
    planned={}
    def choose(ids,state,note,ref=0,claim=None):
        for i in ids:
            if i not in batch or i in planned:raise ValueError(('invalid or repeated',i))
            planned[i]=(state,note,ref,claim)
    def link(ref,*ids):
        assert rows[ref-1]['status'] in ('MEDECIN','PROPOSITION')
        choose(ids,'RENVOI','Variante ou portée voisine. Conserver la citation initiale et comparer au dossier de référence avant toute fusion. Aucune validation transférée.',ref)
    def retire(ids,note):choose(ids,'ECARTER',note)
    def archive(ids,note):choose(ids,'SANS_PREUVE',note)
    def propose(ids,doc,phrase,sl,rel,target,tl,note):
        choose(ids,'PROPOSITION',note,claim=(doc,phrase,sl,rel,target,tl))

    # Terminology links are review cross-references only.
    link(6,9,45,51)
    link(16,8,12,48,52)
    link(17,7,49)
    link(50,569)
    link(78,75,188,189)
    link(3,41,42,44,567,568)
    link(119,116,837)
    link(356,851)
    link(570,582)
    link(99,35)
    link(100,36)
    link(105,235,320,577,917)
    link(106,107,322)
    link(136,104,139)
    link(118,725,833,836,840,841,883)
    link(243,25,84,317,362,368,447,558,856,858)
    link(193,80,358,359,446,450,559,562,593,594)
    link(361,503)
    link(62,135,249,619)
    link(63,286)
    link(64,288)
    link(67,66,289)
    link(58,59)
    link(60,61)
    link(169,823,926)
    link(377,29,323)
    link(667,576)

    S9='ADA_SOC26_S9'
    S6='ADA_SOC26_S6'
    WHO='WHO_HEARTS_D_EN'
    HAS='HAS_PARCOURS_DT2_2025'
    MA='MSPS_RBP_DT2_2013'
    # Document-specific corrections require the same anchor in both corpus snapshots.
    propose([1],HAS,'acidocétose diabétique est rare chez les patients DT2','Complication','COMPLICATION_POSSIBLE','diabète de type 2','TypeDiabete','Conserver la rareté mentionnée et le contexte particulier des iSGLT2. Aucun seuil dérivé.')
    propose([213],'NIDDK_SYMPTOMS','signs and symptoms of a condition called diabetic ketoacidosis','Complication','PRESENTATION_POSSIBLE','diabète de type 1','TypeDiabete','Présentation possible lors de la découverte. Ne pas conclure au type de diabète sur ce seul événement.')
    propose([228],'ADA_DKA','DKA symptoms may include nausea and vomiting','Symptome','SIGNE_POSSIBLE','acidocétose diabétique','Complication','Signe possible selon la liste ADA. Rapprocher de la règle vomissements dans le registre de sécurité. Aucune alerte créée.')
    propose([295,394,396,398,399],S6,'hyperglycemic crisis should be considered in all individuals presenting with polyuria','Manifestation','PEUT_EVOQUER','crise hyperglycémique','SituationClinique','Le passage concerne la crise hyperglycémique en général. Valider la constellation de signes, sans rendre chacun suffisant au diagnostic.')
    propose([166],'NIDDK_HYPO_EN','Drinking too much alcohol without enough food','Situation','FACTEUR_RISQUE_POSSIBLE','hypoglycémie','EvenementGlycemique','Conserver le contexte d’apport alimentaire insuffisant et les facteurs associés.')
    propose([370],S6,'glucose is the preferred treatment for the conscious individual','Nutriment','CORRECTION_DE','hypoglycémie','EvenementGlycemique','Le passage spécifie une personne consciente. Validation des conditions indispensable. Aucune dose importée.')
    propose([267],HAS,'intolérance au glucose glycémie veineuse','AnomalieBiologique','CRITERE_POSSIBLE','prédiabète','EtatMetabolique','Distinguer catégorie biologique et plainte clinique. Vérifier méthode, unités et protocole.')
    propose([351],S6,'fructosamine or CGM can be used for glycemic monitoring','Examen','ALTERNATIVE_DE_SUIVI','équilibre glycémique','ParametreBiologique','Surveillance lorsque l’HbA1c nécessite une alternative. Supprimer la notion de diagnostic du DT2.')
    propose([296],WHO,'Venous plasma glucose is the standard method','MesureBiologique','METHODE_DE_REFERENCE','mesure de la glycémie','Examen','Méthode de mesure dans ce référentiel. Ne détermine pas le type de diabète.')
    propose([297],WHO,'they report glucose values in capillary plasma','MesureBiologique','MESURE_ALTERNATIVE','glycémie','ParametreBiologique','Conserver les limites liées à la disponibilité du laboratoire et au dispositif. Aucun diagnostic automatique.')
    propose([620],WHO,'long term specific complications of diabetes include retinopathy nephropathy and neuropathy','Complication','COMPLICATION_POSSIBLE','diabète','Maladie','Référence générale aux complications à long terme sans sous-type imposé.')
    propose([1010,1011],MA,'diabète constitue un facteur de risque pour les pathologies parodontales','ManifestationBuccale','RISQUE_ACCRU_EN_CAS_DE','diabète','Maladie','La relation porte sur un risque bucco-dentaire. Vérifier le texte de 2013 avec une référence actualisée.')
    propose([366],S9,'genital mycotic infections mitigate risk','ClasseMedicamenteuse','RISQUE_A_VERIFIER','mycoses génitales','EffetIndesirable','Tableau ADA 9.2, ligne iSGLT2 coupée entre deux passages. Relire les colonnes et la page entière avant décision.')
    propose([434,435],S9,'Higher rates of DKA and gastrointestinal side effects','Medicament','EVENEMENT_PLUS_FREQUENT_EN_ESSAI',None,'EvenementIndesirable','Essais de liraglutide dans le DT1. Conserver comparateur et population. Ni causalité certaine ni indication.')
    propose([429],S9,'pramlintide is based on','Medicament','ADJUVANT_ETUDIE','DT1 de l’adulte sous insuline','SituationClinique','Distinguer traitement associé et traitement autonome. Contrôler le statut réglementaire local.')
    propose([448],S9,'a GLP 1 RA can be considered for long term glycemic management','ClasseMedicamenteuse','OPTION_A_EVALUER','diabète après transplantation chez l’adulte','SituationClinique','Gestion à long terme selon l’organe transplanté. Avis spécialisé.')
    propose([302],WHO,'preferably gliclazide can be used as initial','Medicament','OPTION_SOUS_CONDITIONS','diabète de type 2','TypeDiabete','Vérifier le contexte de contre-indication ou d’intolérance à la metformine et l’actualité du guide.')
    propose([316,318],WHO,'if insulin is unsuitable 2 a DPP 4 inhibitor','ClasseMedicamenteuse','AJOUT_ENVISAGE','diabète de type 2','TypeDiabete','Le guide envisage un ajout si l’insuline est inadaptée et limite l’usage systématique. Réévaluer les recommandations actuelles.')
    propose([407,410],S9,'for most adults with type 1 diabetes insulin analogs or inhaled insulin','Insuline','OPTION_DANS_SCHEMA','diabète de type 1 chez l’adulte','SituationClinique','Recommandation 9.2. Vérifier le produit exact et les restrictions de voie, notamment pour l’insuline inhalée.')
    propose([415],S9,'multiple daily doses of prandial injected or inhaled and basal insulin','SchemaTherapeutique','OPTION_POUR','diabète de type 1 chez l’adulte','SituationClinique','Injections multiples dans un schéma basal et prandial. Vérifier les alternatives et les critères individuels.')
    propose([427,485],S9,'multiple daily doses of prandial injected or inhaled and basal insulin','Insuline','COMPOSANTE_DU_SCHEMA','traitement du DT1 chez l’adulte','SchemaTherapeutique','Composante d’un schéma complet. Le lien isolé ne décrit pas une monothérapie.')
    propose([486],S9,'basal insulin alone is the most convenient initial insulin treatment','Insuline','AJOUT_POSSIBLE','diabète de type 2','TypeDiabete','Initiation de l’insulinothérapie dans le DT2. Écarter toute posologie individualisée.')
    propose([505,506],S9,'can be achieved with human NPH insulin or a long acting insulin analog','Insuline','OPTION_BASALE','contrôle de la glycémie à jeun','ObjectifTherapeutique','Section de l’insuline basale. Comparer les profils et le risque d’hypoglycémie sans extrapoler à chaque produit.')
    propose([433,467,471,474],S9,'GRADE trial compared use of insulin glargine U 100 liraglutide sitagliptin and glimepiride','Medicament','ETUDIE_EN_AJOUT','metformine dans le DT2','SituationClinique','Essai GRADE. Conserver le traitement de fond et les critères d’inclusion. Comparaison sans inférence d’indication universelle.')
    propose([509,512],S9,'may confer a lower hypoglycemia risk compared with U 100 glargine','Insuline','RISQUE_COMPARATIF_ETUDIE','hypoglycémie','EvenementGlycemique','Risque potentiellement inférieur à la glargine U-100 dans le DT1. Ne pas transformer la comparaison en causalité.')
    propose([466,501],S9,'severe hypoglycemia was significantly more common in those prescribed glargine or glimepiride','Medicament','FREQUENCE_SUPERIEURE_EN_ESSAI','hypoglycémie sévère','EvenementGlycemique','Essai GRADE. Vérifier les groupes comparés et le traitement associé. Conserver la sévérité et la comparaison.')
    propose([363],S9,'studies of metformin DPP 4 inhibitors SGLT2 inhibitors','ClasseMedicamenteuse','ETUDIE_APRES','transplantation d’organe solide','SituationClinique','Études de portée limitée. Distinguer diabète préexistant et post-transplantation, organes et traitements associés.')
    propose([376],'NIDDK_INSULIN_EN','islet transplantation for some people with type 1 diabetes','Intervention','OPTION_SPECIALISEE','certains patients avec DT1','SituationClinique','Greffe d’îlots. Réserver aux conditions spécialisées et vérifier les critères de sélection.')
    propose([586],'NIDDK_INSULIN_EN','this type of surgery may help some people who have obesity and type 2 diabetes','Intervention','OPTION_SPECIALISEE','DT2 avec obésité','SituationClinique','Chirurgie métabolique dans une population sélectionnée. Vérifier éligibilité et suivi.')
    propose([438,440],S9,'addition of semaglutide or tirzepatide for individuals with type 1 diabetes and obesity','Medicament','ETUDIE_EN_AJOUT','DT1 avec obésité','SituationClinique','Petites séries et études pilotes. Aucune indication de routine déduite. Vérifier la réglementation et les résultats actualisés.')
    propose([783],S9,'for most adults with type 1 diabetes insulin analogs or inhaled insulin','ClasseMedicamenteuse','OPTION_DANS_SCHEMA','diabète de type 1 chez l’adulte','SituationClinique','Comparer à DG-0407. Choix de formulation sous conditions, sans règle de dose.')
    propose([819],S9,'basal insulin includes NPH insulin','Insuline','FORME_DE','insuline basale','ClasseMedicamenteuse','Reclasser comme composant. Cette phrase seule ne prescrit pas un schéma pour le DT1.')
    propose([815],S9,'basal insulin mealtime insulin and correction insulin','Insuline','COMPOSANTE_DU_SCHEMA','remplacement insulinique','SchemaTherapeutique','Rôle de correction uniquement. Aucun calcul de dose.')
    propose([92],'HAS_DT2_RECO','Le DT2 conduit à des complications microvasculaires','Complication','COMPLICATION_POSSIBLE','diabète de type 2','TypeDiabete','La liste inclut des atteintes cardiovasculaires. Préciser lesquelles avec la HAS.')
    propose([553],'HAS_DT2_RECO','Le DT2 conduit à des complications microvasculaires','Complication','COMPLICATION_POSSIBLE','diabète de type 2','TypeDiabete','Regroupement de DG-0062 à DG-0064. Valider la catégorie sans décompter deux fois ses membres.')
    propose([985],MA,'plus rarement à l’occasion d’une céto-acidose','Complication','PRESENTATION_RARE','DT2 de l’enfant ou adolescent','SituationClinique','Passage pédiatrique ancien. Vérification spécialisée et actualisation nécessaires.')
    propose([402],S6,'missed insulin doses','Situation','FACTEUR_DECLENCHANT_POSSIBLE','acidocétose diabétique','Complication','Omission de doses citée parmi les facteurs à examiner. Ne pas en faire un symptôme ni une règle de décision.')
    propose([625],HAS,'peuvent faire diminuer l’index glycémique','Aliment','REPONSE_DEPEND_DU_CONTEXTE','composition et préparation du repas','Situation','Distinguer index glycémique et mesure individuelle. La propriété dépend du repas, sans direction fixe.')
    # Additional cross references to proposals within this batch. No automatic concept merger.
    def near(ref,*ids):
        assert planned[ref][0]=='PROPOSITION'
        choose(ids,'RENVOI','Comparer la portée et le contexte avec la proposition liée. Même famille terminologique, sans fusion automatique.',ref)
    near(1,21)
    near(351,352)
    near(302,306)
    near(316,82,357,463,470,527,850,859)
    near(318,387)

    near(415,416,786)
    near(427,809,816)
    near(485,428,794)
    near(486,481)
    near(433,431)
    near(467,464)
    near(474,472)
    near(471,508)
    near(620,248)
    near(92,343)
    near(553,919)

    near(512,804)

    near(410,714)
    # Complications: distinguish a risk stratum from an outcome.
    link(258,257)
    link(260,636)

    retire([595,596,597,598,599,741,742,743,891,938],'Population, durée, antécédent ou classe de risque. Le sujet ne désigne pas une complication précise.')
    retire([606,607,611,745,1006],'Terme collectif, niveau de risque ou sigle non résolu. Extraire une atteinte nommée avant tout lien.')
    retire([666,672,677],'Exposition ou contexte de risque. Retirer la relation de complication dans ce sens.')
    retire([999,1000,1001],'La cible désigne le nouveau-né. Revoir les circonstances obstétricales et la pathologie avant toute nouvelle extraction.')
    retire([534,535,479,531,614],'Critère de résultat, mécanisme ou événement dans un contexte particulier. La relation de complication directe au diabète est injustifiée par cette extraction.')
    retire([708,709],'Plusieurs pathologies réunies dans un libellé. Séparer les entités et leurs populations avant réextraction.')
    archive([141,142,144,452,539,540,697],'Distinguer maladie rénale associée, critère de sélection du traitement et atteinte attribuée au diabète. Exiger une attribution au sous-type extrait.')
    archive([218,285,287,290,329,334,342,621,622,653,654,710,711,982],'Le terme général, un bilan ou la surveillance de cette lésion ne suffit pas à établir la complication précise et son rattachement. Rechercher une définition clinique dédiée.')
    archive([293,294,341,418,765],'Rechercher une preuve précisant le type de diabète et le contexte aigu, en distinguant facteur déclenchant et conséquence.')
    archive([244,284,451,453,487,488,516,517,538,545,546,549,579,580,584,637,662,676,689,712],'Une pathologie concomitante ou un critère d’étude ne suffit pas à prouver la complication proposée. Documenter indépendamment le sens du lien.')
    archive([600,601,602,603,623,920],'La gravité, la temporalité ou le territoire cardiovasculaire exigent une référence plus spécifique. Ne pas étendre la liste générale de la HAS.')
    # Diagnostic and monitoring
    retire([34,88,90,98,101],'A1C et identification du sous-type confondues. Le passage NIDDK précise les limites pour le DT1 et la grossesse.')
    retire([87,96,110,111,131,234,246,247,278,383,384,385,403,404,551,552,585,587,605,609,615,678,679,681,715,717,762,882,893,907,981,993,996,997],'L’élément décrit un état, une prise en charge, un autre bilan ou un contexte. Retirer le prédicat diagnostique proposé.')
    retire([592,648,688,694,713,722,723,730,769,867,900,904,908,936,973,974,975,988,989,990,991,998,1007],'Indicateur, examen associé ou surveillance. Le passage ne justifie pas l’identification de la maladie cible par cet élément.')
    retire([264,265,266,616,617,618,651,652],'Procédure trop vague ou fragment de libellé. Il manque un test identifié et une indication précise.')
    retire([202,203],'Même confusion que DG-0200 et DG-0201. Les examens sanguins de ce contexte portent sur le bilan rénal.')
    archive([97,108,298,299,319,321,346,347,441,791],'Exiger la finalité, la population, le prélèvement et le protocole. Distinguer mesure, confirmation, classification et suivi.')
    # Nutrition: no dose, no direction inferred from menus or substitutions.
    retire([109,112,113,114,115,120,121,122,123,124,125,126],'Liste ou exemple de composition alimentaire. Suppression de la direction glycémique déduite sans mesure indépendante.')
    retire([199,307,555,624,665,699,735,799,814,889,899,923,924,930,932,986,987],'Catégorie de régime, moment, portion, objectif nutritionnel ou apport global. Aucune direction individuelle déduite.')
    retire([928,929,1002,1003],'La mention d’un supplément ou nutriment ne suffit pas à établir une variation glycémique. Retirer la déduction.')
    archive([392,663,757,886,887],'Vérifier le contexte du jeûne, l’hydratation, le repas et les traitements. Distinguer effet sur la glycémie et autre risque.')
    archive([626,627,628,629,630,631,632,755,756,773,774,775,776,777,778,779,780,781,782,792,793,800,821,885,888,910,927,931,958],'Aucune direction inconditionnelle retenue. Vérifier portion, préparation, substitution, moment de la mesure et population pour cet aliment.')
    # Signs versus circumstances.
    retire([231,242,325,530,554,693,733,734,749],'Mesure, conseil ou expression trop vague pour représenter une manifestation clinique identifiable.')
    retire([30,389,698,763,764,832],'Épisode, circonstance ou maladie intercurrente. Ne pas en faire un signe spécifique du sous-type.')
    retire([273,544,548,983,984],'Facteur associé ou autre affection. Retirer le lien de symptôme direct. Vérifier la cible avant réextraction.')
    archive([95,134,229,330,372,550,633,634,635,655,661,674,675,680],'Le passage ne permet pas d’isoler un signe spécifique du diabète. Distinguer complication, comorbidité, contexte psychosocial et effet du traitement.')
    IDF='IDF_RAMADAN_2021'
    propose([375],S9,'pancreas transplantation should be reserved','Intervention','OPTION_SPECIALISEE','DT1 dans des situations sélectionnées','SituationClinique','Critères stricts de transplantation ou événements récurrents malgré prise en charge optimisée. Avis spécialisé indispensable.')
    propose([367],S9,'SGLT2 inhibitors are not approved for use in people with type 1 diabetes','ClasseMedicamenteuse','INDICATION_NON_APPROUVEE_DANS_SOURCE','diabète de type 1','TypeDiabete','Inversion du lien positif initial. Vérifier pays, édition et risque d’acidocétose. Aucune extrapolation réglementaire locale.')
    propose([442],S9,'contraindicated in type 1 diabetes due to DKA risk','Medicament','CONTRE_INDICATION_DANS_SOURCE','diabète de type 1','TypeDiabete','Le passage ADA sur la sotagliflozine contredit le lien TRAITE. Vérifier réglementation locale et date.')
    propose([478,497,498],S9,'dedicated kidney outcomes trials in people with CKD and type 2 diabetes','Medicament','ETUDIE_DANS','DT2 avec maladie rénale chronique','SituationClinique','Études de résultats rénaux. Ne pas généraliser à toute personne atteinte de DT2.')
    propose([437,439],S9,'particularly semaglutide and tirzepatide','Medicament','EFFET_ETUDIE','réduction de l’HbA1c','CritereBiologique','Résultats comparatifs dans les schémas du DT2. Aucun classement individuel.')
    propose([521],IDF,'studies of repaglinide in people with T2DM that fasted','Medicament','ETUDIE_DANS','DT2 et jeûne du Ramadan','SituationClinique','Tableau d’études et populations à confirmer. Ne pas déduire une consigne de jeûne.')
    propose([848],IDF,'vildagliptin or gliclazide plus metformin','Medicament','ETUDIE_EN_AJOUT','metformine pendant le Ramadan','SituationClinique','Vérifier les bras de l’essai, la population et la formulation. Pas de recommandation individuelle.')
    propose([117,184,388,515],S9,'lower cost medications for glycemic management i e metformin sulfonylureas thiazolidinediones and human insulin','Traitement','OPTION_A_EVALUER','diabète de l’adulte avec obstacle financier','SituationClinique','Considération de coût dans la recommandation ADA 9.30. Risques, type et contre-indications à confirmer par classe.')
    propose([507],S9,'U 100 glargine have been demonstrated to reduce the risk','Insuline','RISQUE_COMPARATIF_ETUDIE','hypoglycémie nocturne ou de niveau 2','EvenementGlycemique','Comparaison à la NPH. Retirer la causalité absolue.')
    propose([969],MA,'traitement par IEC ou ARAII ou diurétique impose une surveillance','Traitement','SURVEILLANCE_DE','créatinine sérique et potassium','ParametreBiologique','Le texte concerne le risque rénal et l’hyperkaliémie. Erreur de cible initiale. Vérifier la référence de 2013.')
    propose([894,895,896,897],IDF,'beta blockers salicylates warfarin and tricyclic antidepressants','Traitement','SIGNAL_A_EXPERTISER','hypoglycémie chez la personne âgée pendant le jeûne','SituationClinique','Liste IDF à confronter aux monographies et traitements associés. Distinguer interaction, masquage des signes et causalité. Ne pas activer comme effet établi.')
    near(184,77)
    near(478,475)
    near(848,846)
    near(969,970)


    near(505,784)


    link(835,839)
    # Treatment attribution and indication errors
    retire([46,76,275,276,277,279,300,378,405,644,656,683,724,726,903,912,943,979,980,992,1004,1005],'La population, le moment de prise, une catégorie générique ou le type de traitement remplace une entité clinique identifiable. Retirer le triplet brut.')
    retire([480,482,483,514,563,682,685,690,806,807,881,935,937,939,940,941,942,944,945,946,947],'La cible est une stratégie thérapeutique, un dispositif ou un traitement. Ne pas l’encoder comme une maladie traitée.')
    retire([386,556,643,696,701,702,703,704,729,761,768,770,772,976],'Programme, intervention non médicamenteuse ou information éducative. Le schéma attribue à tort un rôle de médicament.')
    retire([744,747,861,933],'Libellé composite, sigle ambigu ou transcription à restaurer. Réextraire les substances distinctes avant toute assertion.')
    retire([183,304,333,335,336,445,565,566,727,977,978],'Le contexte, une orientation, un traitement concomitant ou une autre indication ne suffit pas à établir le triplet TRAITE dans le graphe du diabète.')
    retire([436],'L’étude du liraglutide dans le DT1 ne justifie pas une indication de routine. Voir DG-0434 et DG-0435.')
    archive([11,18,156,171,181,311,340,355,369,379,408,409,455,456,458,459,461,462,469,494,495,518,522,523,524,528,541,571,572,578,581,645,842,934],'Rechercher une indication explicite pour la molécule ou formulation exacte et la population. Une mention de classe, un tableau de coût ou un essai isolé ne suffit pas.')
    archive([500,502,510,511,513,746,748,785,787,801,802,803,805,811,817,818,820,828,829,831,834,853,854,863,865,868,874,875,876,914,921,922,948],'Distinguer formulation, mélange, voie, fréquence et type de diabète. Le schéma ou la cohorte ne démontre pas une indication générale de ce produit.')
    # Adverse-event attribution
    retire([5,43,173,412,419,420,421,422,425,767,771,824,826],'Rôle inadapté, résultat indéterminé, technologie ou légende de schéma. Aucune causalité médicamenteuse à retenir de cette extraction.')
    retire([73,74],'Le risque est un critère de choix ou concerne plusieurs traitements. Vérifier les négations et associations. Voir aussi DG-0069 et DG-0179.')
    retire([190],'Le passage NIDDK évoque une perte de poids possible pour cette classe. Le sens du lien extrait n’est pas justifié.')
    retire([490,491,492,493],'Paragraphe commun à plusieurs molécules avec effet local ou général. Ne pas attribuer la liste entière à l’exénatide seul.')
    retire([952],'La discussion porte sur les associations bloquant le système rénine-angiotensine. Ne pas isoler l’IEC à partir de cette phrase.')
    archive([24,339,360,365,380,432,449,460,473,496,542,560,588,751,847,849,857,860,892,911,925,1009],'Exiger une source distinguant traitement isolé, association, risque comparé et négation. Une colonne hypoglycémie ne suffit pas à établir la causalité.')
    archive([303,305,309,310,406,417,468,484,504,519,520,810,830,852,855,862,864,869,870,871,872,873,877,878,879,880,913],'Vérifier le comparateur, la formulation, le contexte de jeûne et les autres traitements. Conserver la distinction entre fréquence observée et causalité.')
    # Second reading of the closest concordances found outside the initial citations.
    def reopen(*ids):
        for i in ids:
            if planned[i][0]!='SANS_PREUVE':raise ValueError(i)
            del planned[i]
    reopen(95,134,339,355,360,365,380,418,432,460,581,584,629,633,634,756,775,780,802,847,849,852,853,854,855,879,892,519,520,141,452,539,540,451,453,11)
    propose([95],'MSPS_JMD_2024','personnes vivant avec le diabète ressentent une détresse','Retentissement','RAPPORTE_CHEZ','personnes vivant avec le diabète','Population','Détresse rapportée. Le texte cite une enquête. Ni symptôme diagnostique ni estimation généralisable sans méthodologie.')
    propose([134],'NIDDK_EATING','sleeping too much or too little may raise','Comportement','PEUT_AUGMENTER','glycémie','ParametreBiologique','Lien possible avec la durée du sommeil. La relation de symptôme initiale est retirée.')
    propose([339],IDF,'low risk of hypoglycaemia with pioglitazone','Medicament','RISQUE_DECRIT_COMME_FAIBLE','hypoglycémie','EvenementGlycemique','Contexte du Ramadan dans ce guide. Aucune conclusion sur les adaptations de dose ou les associations.')
    propose([355],IDF,'two RCTs on insulin secretagogues','ClasseMedicamenteuse','ETUDIE_DANS','DT2 et jeûne du Ramadan','SituationClinique','Comparer les molécules des deux essais. Ne pas extrapoler aux autres sécrétagogues.')
    propose([360,365],S9,'SGLT2 inhibitors and GLP 1 RAs are associated with lower risk of hypoglycemia','ClasseMedicamenteuse','RISQUE_COMPARATIF_A_PRECISER','hypoglycémie','EvenementGlycemique','La formulation indique un risque inférieur. Vérifier le comparateur dans le texte complet et les associations.')
    propose([380],S6,'acarbose inhibits sucrose breakdown','Medicament','INHIBE','dégradation du saccharose','Processus','Le texte décrit un risque de retard de correction, et non la cause de l’épisode. Toute conduite à tenir reste hors graphe.')
    propose([418],WHO,'ketosis prone type 2 diabetes presents with ketosis','Manifestation','PRESENTATION_POSSIBLE','forme de DT2 à tendance cétosique','SousTypeDiabete','Limiter à la forme nommée dans le tableau. Vérifier la classification actuelle.')
    propose([432],IDF,'like liraglutide the risk of hypoglycaemia during Ramadan is low','Medicament','RISQUE_DECRIT_COMME_FAIBLE','hypoglycémie pendant le Ramadan','EvenementGlycemique','Comparaison indirecte. Vérifier traitement associé et niveau de preuve.')
    propose([460],IDF,'lixisenatide and basal insulin 4 3 compared','Medicament','FREQUENCE_COMPAREE','hypoglycémie sous insuline basale','EvenementGlycemique','Comparaison de deux associations pendant le Ramadan. Ne pas attribuer l’effet à la molécule seule.')
    propose([581],HAS,'patients DT2 traités par sulfamides hypoglycémiants ou glinides','ClasseMedicamenteuse','TRAITEMENT_MENTIONNE','DT2 dans le cadre de l’autosurveillance','SituationClinique','Vérifier le sens de sulfamides hypoglycémiants. Mention de patients traités, sans prescription déduite.')
    propose([584],HAS,'patients DT2 ont une stéatose hépatique','Affection','ASSOCIEE_A','diabète de type 2','TypeDiabete','Conserver la distinction entre association métabolique et causalité. Aucune fréquence reprise.')
    propose([629],HAS,'les amidons possèdent des variations importantes','Nutriment','VARIABILITE_DE','index glycémique','ParametreNutritionnel','Variabilité selon le produit. Supprimer la variation glycémique uniforme.')
    propose([633],MA,'la dépression est courante chez les personnes atteintes de diabète','Affection','ASSOCIEE_A','diabète','Maladie','Référence marocaine ancienne. Distinguer comorbidité et symptôme. Actualiser avant utilisation.')
    near(633,634)
    propose([756],IDF,'delay in the rise of blood glucose due to the high levels of fat','Nutriment','PEUT_RETARDER','élévation postprandiale de la glycémie','Processus','Contexte de repas riche en lipides. Aucune règle d’administration d’insuline.')
    propose([775],IDF,'sugary drinks and treats that can impact','Boisson','EFFET_POSSIBLE','glycémie après repas','ParametreBiologique','Repas riche en glucides pendant le Ramadan. Impossible d’isoler une variation chiffrée.')
    propose([780],IDF,'dates to raise blood glucose levels','Aliment','EFFET_RECHERCHE','élévation de la glycémie à la rupture du jeûne','Objectif','Conserver le contexte IDF et vérifier la portion. Ne pas déduire de protocole de secours.')
    propose([802],IDF,'glargine U 100 in individuals with well controlled T1DM','Insuline','ETUDIE_DANS','DT1 bien contrôlé durant le jeûne','SituationClinique','Données observationnelles chez des personnes sélectionnées. Ne pas en conclure que le jeûne est sûr.')
    propose([847],IDF,'lower incidences of hypoglycaemia with vildagliptin','Medicament','FREQUENCE_INFERIEURE_DANS_ETUDES','hypoglycémie pendant le Ramadan','EvenementGlycemique','Comparateur sulfamides. Conserver le contexte des études, sans déduire l’absence de risque.')
    propose([849],IDF,'individuals on DPP4 inhibitors had a lower risk','ClasseMedicamenteuse','RISQUE_COMPARATIF_ETUDIE','hypoglycémie pendant le Ramadan','EvenementGlycemique','Comparaison aux sécrétagogues. Vérifier le comparateur et les critères de sévérité.')
    propose([852],IDF,'rates of confirmed hypoglycaemia during Ramadan were','Medicament','EVENEMENT_OBSERVE','hypoglycémie pendant le Ramadan','EvenementGlycemique','Cohorte sous gliclazide à libération modifiée, avec ou sans autres traitements. Aucune causalité individuelle.')
    near(852,855)
    propose([853],IDF,'people with T2DM treated with gliclazide MR','Medicament','ETUDIE_DANS','DT2 et jeûne du Ramadan','SituationClinique','Cohorte observationnelle. Conserver formulation à libération modifiée et traitements associés.')
    near(853,854)
    propose([879],IDF,'IDegAsp showed reduced hypoglycaemia compared to','Association','FREQUENCE_COMPAREE','hypoglycémie','EvenementGlycemique','Comparaison à BIAsp 30 dans cet essai. Vérifier les formulations exactes.')
    retire([892],'Les risques varient entre agents selon le texte. Retirer le prédicat commun à tous les antidiabétiques.')
    propose([520],IDF,'similar or a reduced risk of hypoglycaemia with repaglinide','Medicament','RISQUE_COMPARATIF_ETUDIE','hypoglycémie','EvenementGlycemique','Résultats similaires ou inférieurs dans les essais du Ramadan. Comparateurs à confirmer.')
    near(520,519)
    propose([141],S9,'for individuals with type 2 diabetes and CKD','MaladieRenale','COMORBIDITE_DANS','DT2 avec atteinte rénale chronique','SituationClinique','Critère de sélection thérapeutique, sans attribution étiologique. Distinguer maladie rénale diabétique et autre cause.')
    near(141,452,539,540)
    propose([451],S9,'type 2 diabetes obesity and symptomatic HFpEF','Affection','COMORBIDITE_DANS','DT2 avec obésité','SituationClinique','Conserver la forme symptomatique à fraction d’éjection préservée. Pas de conclusion causale.')
    near(584,453)
    retire([11],'Le mot insulin est contenu dans insulin resistance. Cette occurrence ne démontre pas un traitement par insuline.')
    if set(planned)!=set(batch):raise ValueError('Batch mismatch')
    # Same-document anchor and source overlap. Matches never create approvals.
    from functools import lru_cache
    @lru_cache(None)
    def hits(term):
        forms=lookup.get(norm(term),[norm(term)])
        return {k for k in N if any(' '+f+' ' in padded[k] for f in forms)}
    padded={k:' '+words[k]+' ' for k in N}
    def cite(doc,phrase):
        marker=norm(phrase)
        def options(lib):
            return [k for k in lib if k.startswith(doc+'_') and marker in words[k]]
        pairs=[(len(G[k]&G[z]),k,z) for k in options(N) for z in options(O)]
        if not pairs:raise ValueError((doc,phrase))
        _,k,z=max(pairs)
        return k,z
    for i,x in batch.items():
        state,note,ref,claim=planned[i]
        r=R[i-1]
        sx,tx=hits(r['s']),hits(r['t'])
        candidates=sx&tx
        def rank(k):
            dist=evaluate(k,r)[2]
            return (dist, k not in x['all_new'],k)
        nearest=sorted(candidates,key=rank)[:3]
        x['batch4']=dict(before=x['status'],subject_hits=len(sx),target_hits=len(tx),both=len(candidates),nearest=nearest,link=rows[ref-1]['id'] if ref else '')
        x['prior_status']=x['status']
        x['previous_reason']=x['reason']
        x['previous_chunk']=x['chunk']
        x['previous_legacy']=x['legacy']
        x['status']=state
        x['reason']=note
        x['question']='Ne pas approuver ce triplet.'
        if ref:
            dest=rows[ref-1]
            x['fix']='Comparer à '+dest['id']+' · '+dest['subject']+' → '+dest['target']
            x['related']=list(dict.fromkeys([dest['id']]+x['related']))
        elif claim:
            doc,phrase,sl,rel,target,tl=claim
            k,z=cite(doc,phrase)
            target=target or x['target']
            x['revision']=dict(subject=x['subject'],sl=sl,relation=rel,target=target,tl=tl,scope=note,anchor=phrase,paired=True,source=k,reference=z)
            x['fix']=f"{x['subject']} [{sl}] → {rel} → {target} [{tl}]"
            meta=N[k]['metadata']
            x.update(chunk=k,doc=meta['doc_id'],section=meta['section'],url=meta['url'],excerpt=snippet(k,r,phrase),legacy_excerpt=snippet(z,r,phrase))
            if not all(norm(phrase) in norm(x[t]) for t in ('excerpt','legacy_excerpt')):raise ValueError(('anchor',i))
            if i in {1,213,228,295,394,396,398,399,402,985,166,370,367,442,434,435,894,895,896,897,969}:x['priority']='P1'
            x['question']='Vérifier dans le document intégral la formulation, la population, les limites et la date. N’approuver que la proposition corrigée après examen médical.'
        elif state=='SANS_PREUVE':
            x['fix']='Archiver sans activation. Nouvelle preuve exigée pour toute réouverture.'
            x['question']='Retrouver une phrase ou un tableau qui relie explicitement les termes et précise les conditions.'
        else:
            x['fix']='Extraction écartée. La décision concerne le lien brut uniquement.'
        if x['approved'] or x['eligible']:raise ValueError(i)
    return rows

if __name__=='__main__':
    data=finish_batch(corrected(second_pass()))
    info=dict(candidates=finger,corpus=sha('data/v3/chunks.jsonl'),legacy=sha('data/v2/step3_chunks/chunks.jsonl'),rows=data)
    Path('data/v3/review.json').write_text(json.dumps(info,ensure_ascii=False,indent=1),encoding='utf8')
    print(C(x['status'] for x in data),C(x['type'] for x in data if x['eligible']))
    for t in schema:print(t,C(x['status'] for x in data if x['type']==t))
    print('schema',sum(not x['schema'] for x in data),'near',sum(bool(x['related']) for x in data),'anchors missing',[(x['id'],x['anchor']) for x in data if x['anchor'] and norm(x['anchor']) not in norm(x['excerpt'])])
    print('held',[(x['id'],x['subject'],x['target'],x['sl'],x['tl']) for x in data if x['status']=='MEDECIN' and not x['eligible']])

def export(rows):
    from html import escape
    def e(v):return escape(str(v))
    names={'RENVOI':'Rapprochement','SANS_PREUVE':'Preuve insuffisante','PROPOSITION':'Correction à valider','RETIRE':'Lien retiré','ECARTER':'Extraction écartée','REFORMULER':'À reformuler','MEDECIN':'Avis médical','ECART':'Écart à examiner','SOURCE':'Source à préciser','SCHEMA':'Schéma à revoir','CONTEXTE':'Sens à établir','DKA':'Acidocétose · schéma'}
    def group(x):return 'DKA' if x['status']=='MEDECIN' and not x['eligible'] else x['status']
    def safe(v):
        s=str(v)
        return "'"+s if s.lstrip().startswith(('=','+','-','@')) else s
    cross=collections.defaultdict(list)
    for r in rows:
        if r["status"]=="RENVOI":
            cross[r["batch4"]["link"]].append(r["id"])
    rows=sorted(rows,key=lambda x:(x['priority'],x['id']))
    for file,subset in [('avis_medical', [x for x in rows if x['status'] in ('MEDECIN','PROPOSITION')]),('revue_653',[x for x in rows if 'batch4' in x]),('avis_lot4',[x for x in rows if 'batch4' in x and x['status']=='PROPOSITION']),('preuves_a_rechercher',[x for x in rows if x['status']=='SANS_PREUVE']),('relations_1012',rows),('seconde_revue',[x for x in rows if 'initial' in x])]:
        with open('docs/'+file+'.csv','w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f,delimiter=';')
            w.writerow('ID;Priorité;Statut;Sujet;Relation;Cible;Sens;Remarque;Correction ou réserve;Question;Document;Section;URL;Passage;Extrait;Ancien passage;Ancien extrait;À rapprocher;Décision;Reformulation et conditions;Page et édition;Médecin;Date;Justification;Statut initial;Décision documentaire;Indices à vérifier;Passages contrôlés;Lot avant correction;Catégorie sujet corrigée;Relation proposée;Cible proposée;Catégorie cible corrigée;Repère textuel;Référence antérieure;Passage antérieur;Référence à comparer;Occurrences conjointes par passage v3;Passages candidats à relire;Motif antérieur;Rapprochements reçus;Document initial;Extrait initial avant correction;Piste de recherche non validée;URL de la piste'.split(';'))
            for x in subset:
                y=x.get('revision',{})
                initial=x.get('previous_chunk',x['chunk'])
                candidate=R[int(x['id'][3:])-1]
                near=x.get("batch4",{}).get("nearest",[])
                hint=near[0] if near and x["status"]=="SANS_PREUVE" else None
                w.writerow(map(safe,[x['id'],x['priority'],names[group(x)],x['subject'],x['type'],x['target'],x['direction'],x['reason'],x['fix'],x['question'],x['doc'],x['section'],x['url'],x['chunk'],x['excerpt'],y.get('reference',x['legacy']),x['legacy_excerpt'],', '.join(x['related']),'En attente','','','','','',x.get('initial',''),x.get('action',''),x.get('signals',''),len(x.get('checks',[])) or '',x.get('prior_status',''),y.get('sl',''),y.get('relation',''),y.get('target',''),y.get('tl',''),y.get('anchor',''),x.get('previous_legacy',''),x.get('previous_chunk',''),x.get('batch4',{}).get('link',''),x.get('batch4',{}).get('both',''),', '.join(x.get('batch4',{}).get('nearest',[])),x.get('previous_reason',''),', '.join(cross[x['id']]),N[initial]['metadata']['doc_id'],snippet(initial,candidate) if initial!=x['chunk'] else '',snippet(hint,candidate) if hint else '',N[hint]['metadata']['url'] if hint else '']))
    body=['''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>DiaGuide | Revue des relations</title>
<style>body{margin:0 auto;padding:3% 5%;max-width:1120px;font:16px/1.5 system-ui;color:#153445;background:#f4f7f6}h1{font-size:clamp(28px,4vw,46px);letter-spacing:-.04em;margin:8px 0}strong,a{color:#006b65}nav{position:sticky;top:0;background:#f4f7f6;padding:12px 0;display:flex;flex-wrap:wrap;gap:8px;align-items:center}select,input{padding:10px;border:1px solid #9ab2b6;border-radius:6px;font:inherit;max-width:100%}input{flex:1;min-width:170px}details{background:white;border-bottom:1px solid #d2e2e1;padding:14px;overflow-wrap:anywhere}summary{cursor:pointer}small{display:inline-block;color:#586977;min-width:125px}b{font:600 13px system-ui;color:#146c69}em{float:right;color:#8b451e;font-style:normal;font-size:14px}blockquote{margin:10px 0;background:#f4f7f6;padding:12px;border-left:3px solid #18867e}@media(max-width:720px){em{display:block;float:none}nav{position:static}}</style>
<strong>DIAGUIDE &nbsp; / &nbsp; PHASE 1 &nbsp; / &nbsp; NEO4J</strong>
<h1>1 012 relations examinées</h1>
<p><strong>62 en attente dans Streamlit · 950 bloquées dont NPROP corrections à examiner · 0 validée</strong></p>
<p>Contrôle automatique des passages, des termes et des catégories, complété par une lecture ciblée. Les indices automatiques repèrent des mots voisins, sans déterminer leur portée. Une extraction écartée reste archivée. Les extraits proviennent de deux découpages du même corpus. Ils ne constituent pas deux confirmations indépendantes. Les relations affichées sont des hypothèses.</p>
<p>Pour les corrections, le résumé montre l’extraction initiale. Ouvrir la fiche pour lire la proposition en vert. Lot de 653 dossiers · 100 propositions, 114 rapprochements, 249 exclusions et 190 archives faute de preuve suffisante. Les rapprochements signalent des dossiers voisins, sans fusion. Les liens sans preuve suffisante restent archivés. Commencer par les dossiers P1 de la liste médicale et les 4 dossiers d’acidocétose bloqués. P1 indique une priorité de lecture heuristique, sans valeur de triage. Vérifier le document intégral et consigner la décision, les limites et la référence dans le registre CSV. Les neuf règles d’urgence ont leur propre registre.</p>
<nav><input aria-label="Rechercher" placeholder="ID, terme, source, extrait…"><select aria-label="Statut" id="statusFilter"><option value="">Tous les statuts</option>''']
    counts=C(group(x) for x in rows)
    for g in ['MEDECIN','PROPOSITION','DKA','RETIRE','ECARTER','RENVOI','SANS_PREUVE']:
        body.append(f'<option value="{g}">{names[g]} ({counts[g]})</option>')
    body.append('</select><select aria-label="Relation"><option value="">Toutes les relations</option>'+''.join(f'<option>{e(v)}</option>' for v in sorted({x['type'] for x in rows}))+'</select><select aria-label="Priorité"><option value="">P1 et P2</option><option>P1</option><option>P2</option></select><output>1012</output></nav>')
    for x in rows:
        g=group(x)
        doc=e(x['doc'])
        if x['url'].startswith(('https://','http://')):
            doc=f'<a target="_blank" rel="noopener noreferrer" href="{e(x["url"])}">{doc}</a>'
        body.append(f"""<details data-g="{g}" data-t="{e(x['type'])}" data-p="{x['priority']}"><summary><small>{x['id']} · {x['priority']}</small> <em>{names[g]}</em> {e(x['subject'])} <b>→ {e(x['type'])} {e(x['direction'])} →</b> {e(x['target'])}</summary>
        <small>{e(x.get('prior_status',x.get('initial','')))} · Indices dans les passages liés (à vérifier) · {e(x.get('signals','—'))}</small><p>{e(x['reason'])} <strong>{e(x['fix'])}</strong></p><p>{e(x['question'])}</p>
        {doc} · {e(x['section'])}<p>Passage actuel · {e(x['chunk'])}</p><blockquote>{e(x['excerpt'])}</blockquote>
        Passage du corpus initial · {e(x.get('revision',{}).get('reference',x['legacy']))}<blockquote>{e(x['legacy_excerpt'])}</blockquote>
        <small>Catégories initiales · {e(x['sl'])} → {e(x['tl'])} &nbsp; | &nbsp; Rapprochements possibles · {e(', '.join(dict.fromkeys(x['related']+cross[x['id']])) or '—')}</small></details>""")
    body.append(r"""<script>
const [q,g,t,p]=document.querySelectorAll('input,select'),out=document.querySelector('output');
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const all=Array.from(document.querySelectorAll('details'),d=>[d,norm(d.textContent)]);
function filter(){let n=0;const term=norm(q.value.trim());for(const [d,s] of all){d.hidden=!!((g.value&&g.value!==d.dataset.g)||(t.value&&t.value!==d.dataset.t)||(p.value&&p.value!==d.dataset.p)||!s.includes(term));if(!d.hidden)n++}out.value=n+' / 1012'}
document.querySelector('nav').oninput=filter;filter()</script></html>""")
    Path('docs/audit_relations.html').write_text(''.join(body).replace('NPROP',str(counts['PROPOSITION'])),encoding='utf8')

if __name__=='__main__':
    export(data)

