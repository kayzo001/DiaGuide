"""Run only in an isolated, disposable graph. Never modify actual review records."""
import os
import unittest
from uuid import uuid4
from diaguide import graph


@unittest.skipUnless(os.getenv("DG_TEST_GRAPH")=="temporary","requires isolated Neo4j")
class GraphReview(unittest.TestCase):
    def test_review_and_remove(self):
        uid="dgtest"+uuid4().hex
        try:
            row=graph.run("CREATE (s:Entite {nom:$id,key:$id}), (t:Entite {nom:'X',key:$target}), "
                          "(d:Document {doc_id:$id})-[:CONTIENT]->(c:Chunk {chunk_id:$id}), "
                          "(s)-[r:TRAITE {sources:[$id],valide:false}]->(t) RETURN elementId(r) AS id",id=uid,target=uid+"x")[0]
            graph.set_relation(row["id"],"valider","test fixture",uid)
            facts,hits=graph.graph_retrieve(uid,10,10)
            self.assertTrue(facts)
            self.assertEqual(hits[0][0],uid)
            graph.remove_document(uid)
            self.assertFalse(graph.graph_retrieve(uid,10,10)[0])
        finally:
            graph.run("MATCH (n) WHERE n.key IN [$id,$target] OR n.doc_id=$id OR n.chunk_id=$id DETACH DELETE n",id=uid,target=uid+"x")
            graph.refresh_cache()

    def test_rejection(self):
        uid="dgtest"+uuid4().hex
        try:
            r=graph.run("CREATE (s:Entite {key:$id}), (t:Entite {key:$target}), (c:Chunk {chunk_id:$id}), "
                        "(s)-[r:TRAITE {sources:[$id],valide:false}]->(t) RETURN elementId(r) AS id",id=uid,target=uid+"x")[0]
            graph.set_relation(r["id"],"rejeter","test fixture",uid)
            self.assertFalse(graph.graph_retrieve(uid,10,10)[0])
            with self.assertRaises(ValueError):
                graph.set_relation(r["id"],"valider","test fixture",uid)
        finally:
            graph.run("MATCH (n) WHERE n.key IN [$id,$target] OR n.chunk_id=$id DETACH DELETE n",id=uid,target=uid+"x")
            graph.refresh_cache()
