// Emergency thresholds entered BY HAND (RG 30), never extracted. TO BE VALIDATED BY A DOCTOR.
// Doctor check points:
//  - RG 09 uses "> 250 mg/dL"; the HAS source writes ">= 2,5 g/l (13,9 mmol/l) et cetonurie positive".
//  - Symptom lists below are the team's choice from the cited sources.

MERGE (u1:Entite:Urgence {key: 'hypoglycemie severe'})
  SET u1.nom = 'Hypoglycémie sévère', u1.nom_en = 'Severe hypoglycemia', u1.regle = 'RG 08',
      u1.source = 'ADA_SOC26_S6', u1.a_valider_par_medecin = true, u1.valide = false, u1.saisie_manuelle = true;

MERGE (u2:Entite:Urgence {key: 'acidocetose diabetique'})
  SET u2.nom = 'Acidocétose diabétique', u2.nom_en = 'Diabetic ketoacidosis', u2.regle = 'RG 09',
      u2.source = 'HAS_PARCOURS_DT2_2025', u2.a_valider_par_medecin = true, u2.valide = false, u2.saisie_manuelle = true;

MERGE (s1:Entite:SeuilGlycemique {key: 'seuil hypoglycemie niveau 2'})
  SET s1.nom = 'Glycémie < 54 mg/dL (3,0 mmol/L, 0,54 g/L)', s1.operateur = '<', s1.valeur_mgdl = 54.0,
      s1.valeur_mmol = 3.0, s1.valeur_gl = 0.54, s1.conditions = [],
      s1.source = 'ADA_SOC26_S6', s1.regle = 'RG 08', s1.a_valider_par_medecin = true, s1.valide = false, s1.saisie_manuelle = true;
MERGE (s2:Entite:SeuilGlycemique {key: 'seuil hyperglycemie cetose'})
  SET s2.nom = 'Glycémie > 250 mg/dL (13,9 mmol/L, 2,5 g/L) avec cétones, vomissements ou respiration rapide',
      s2.operateur = '>', s2.valeur_mgdl = 250.0, s2.valeur_mmol = 13.9, s2.valeur_gl = 2.5,
      s2.conditions = ['cétones', 'vomissements', 'respiration rapide'],
      s2.source = 'HAS_PARCOURS_DT2_2025', s2.regle = 'RG 09', s2.a_valider_par_medecin = true, s2.valide = false, s2.saisie_manuelle = true;

MATCH (s1:SeuilGlycemique {key: 'seuil hypoglycemie niveau 2'}), (u1:Urgence {key: 'hypoglycemie severe'})
MERGE (s1)-[r1:DECLENCHE]->(u1) SET r1.valide = false, r1.source = 'ADA_SOC26_S6', r1.a_valider_par_medecin = true;
MATCH (s2:SeuilGlycemique {key: 'seuil hyperglycemie cetose'}), (u2:Urgence {key: 'acidocetose diabetique'})
MERGE (s2)-[r2:DECLENCHE]->(u2) SET r2.valide = false, r2.source = 'HAS_PARCOURS_DT2_2025', r2.a_valider_par_medecin = true;

// suffisant=true: the sign alone means emergency; otherwise 2 signs of the same emergency are needed.
// Signs of emergency (aliases = normalized FR/EN words matched in the question, emergency level 2)
UNWIND [
  ['confusion', 'Confusion', ['confus', 'confusion', 'confused'], 'hypoglycemie severe', 'ADA_HYPO', true],
  ['perte de connaissance', 'Perte de connaissance', ['perte de connaissance', 'evanoui', 'unconscious', 'passed out', 'faint'], 'hypoglycemie severe', 'ADA_HYPO', true],
  ['convulsions', 'Convulsions', ['convuls', 'seizure'], 'hypoglycemie severe', 'ADA_HYPO', true],
  ['vomissements', 'Vomissements', ['vomi', 'vomit'], 'acidocetose diabetique', 'ADA_DKA', false],
  ['respiration rapide', 'Respiration rapide', ['respire vite', 'respiration rapide', 'rapid breathing', 'breathing fast'], 'acidocetose diabetique', 'ADA_DKA', false],
  ['haleine fruitee', 'Haleine fruitée', ['haleine fruitee', 'sent le fruit', 'odeur de fruit', 'fruity breath'], 'acidocetose diabetique', 'ADA_DKA', false],
  ['cetones', 'Cétones', ['ceton', 'keton'], 'acidocetose diabetique', 'ADA_DKA', false]
] AS row
MERGE (s:Entite:Symptome {key: row[0]})
  SET s.nom = row[1], s.alias = row[2], s.suffisant = row[5], s.valide = false, s.saisie_manuelle = true
WITH s, row
MATCH (u:Urgence {key: row[3]})
MERGE (s)-[r:SIGNE_DE]->(u)
  SET r.valide = false, r.source = row[4], r.a_valider_par_medecin = true, r.saisie_manuelle = true;
