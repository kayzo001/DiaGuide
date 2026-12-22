// DiaGuide graph schema (Neo4j 5). Run once; graph.py applies it automatically.
CREATE CONSTRAINT document_id IF NOT EXISTS FOR (d:Document) REQUIRE d.doc_id IS UNIQUE;
CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.chunk_id IS UNIQUE;
CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (e:Entite) REQUIRE e.key IS UNIQUE;
CREATE INDEX entity_label IF NOT EXISTS FOR (e:Entite) ON (e.label);
// Legacy :Entite labels include:
//   TypeDiabete, Symptome, Medicament, EffetIndesirable, Complication, Aliment, Examen, SeuilGlycemique, Urgence, Glycemie
// Relations (every extracted one has valide:false until reviewed, RG 29):
//   (Document)-[:CONTIENT]->(Chunk)
//   (Chunk)-[:MENTIONNE]->(Entite)
//   (Medicament)-[:TRAITE]->(TypeDiabete)
//   (Medicament)-[:PROVOQUE]->(EffetIndesirable)
//   (Aliment)-[:INFLUENCE {sens}]->(Glycemie)
//   (Symptome)-[:SIGNE_DE]->(Urgence|TypeDiabete)
//   (Complication)-[:COMPLIQUE]->(TypeDiabete)
//   (Examen)-[:DIAGNOSTIQUE]->(TypeDiabete)
//   (SeuilGlycemique)-[:DECLENCHE]->(Urgence)


// Claims are reified so corrected predicates and contextual roles cannot overwrite a legacy edge.
// (TraceRevue)-[:RATTACHE_A]->(DossierRevue)-[:VERSION]->(VersionRevue)
// (VersionRevue)-[:SUJET|CIBLE]->(ConceptRevue)
// (VersionRevue)-[:JUSTIFIE_PAR]->(Chunk)
// (VersionRevue)-[:AVIS]->(AvisMedical)
CREATE CONSTRAINT review_id IF NOT EXISTS FOR (n:DossierRevue) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT version_hash IF NOT EXISTS FOR (n:VersionRevue) REQUIRE n.hash IS UNIQUE;
CREATE CONSTRAINT trace_id IF NOT EXISTS FOR (n:TraceRevue) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT medical_id IF NOT EXISTS FOR (n:AvisMedical) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT concept_id IF NOT EXISTS FOR (n:ConceptRevue) REQUIRE n.key IS UNIQUE;
CREATE CONSTRAINT edition_key IF NOT EXISTS FOR (n:EditionGuide) REQUIRE n.key IS UNIQUE;
CREATE INDEX review_statement IF NOT EXISTS FOR (n:VersionRevue) ON (n.skey,n.predicate,n.tkey);
