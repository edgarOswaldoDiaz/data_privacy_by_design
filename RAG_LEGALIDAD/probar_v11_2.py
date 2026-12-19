"""Regresiones V11.2 sin Ollama ni ChromaDB. Opcional: repetir auditoría del ZIP original."""
import argparse
import json
import unittest
import zipfile
from unittest.mock import patch
from probar_v11_1 import FakeCollection, row, CASE
import rag
from documentary_refs import audit_documentary_mentions, official_article_headings
from citation_validator import validate_citations

def article(framework, num, body, part=1):
    f=row(num, body)
    f["id"]=f"{framework}_{num}_{part}"
    f["metadata"].update(normativa=framework, source=f"{framework}.md",
                         parte_articulo=part, chunk=part)
    return f

class RegressionTests(unittest.TestCase):
    def test_literal_remission_to_external_law(self):
        fragment=article("RGPD",2,"Artículo 2. La Directiva 2000/31/CE incluye sus artículos 12 a 15.")
        with patch.object(rag,"stream_answer",side_effect=AssertionError("No generar")):
            r=rag.ask("¿Qué establece el artículo 2 del RGPD?",FakeCollection([fragment]),mode="auto")
        self.assertTrue(r["citation_validation"]["valid"])
        self.assertEqual(r["citation_validation"]["summary"]["referencias_validas"],1)
        mentions=r["documentary_references"]["menciones"]
        self.assertEqual(len(mentions),1)
        self.assertIn("12 a 15",mentions[0]["mencion_literal"])
        self.assertIn("Directiva",mentions[0]["contexto_literal"])
        self.assertNotIn("normativa_destino",mentions[0])
        self.assertEqual(r["verification_status"],"referencias_comprobadas_no_certificacion_juridica")

    def test_direct_principles_and_full_long_article(self):
        fragments=[article("RGPD",5,"Artículo 5. " + "texto "+str(i)+" "+("evidencia "*1000),i) for i in range(1,4)]
        with patch.object(rag,"stream_answer",side_effect=AssertionError("No generar")), patch.object(rag,"get_embedding",side_effect=AssertionError("No embedding")):
            r=rag.ask("¿Qué principios establece el artículo 5 del RGPD?",FakeCollection(fragments),mode="auto")
        self.assertEqual(r["response_mode"],"extractivo")
        self.assertEqual(r["omitted_fragments"],0)
        self.assertEqual(len(r["fragments"]),3)
        self.assertEqual(len(r["sources"]),3)
        self.assertIsNone(r["generation_model"])
        self.assertEqual(r["metrics"]["generation_seconds"],0)
        self.assertTrue(all(f["content"] in r["answer"] for f in fragments))

    def test_long_ai_article_and_explain_route(self):
        self.assertTrue(rag.direct_document_query("¿Qué establece el artículo 5 del EU AI Act respecto de prácticas prohibidas?"))
        self.assertFalse(rag.direct_document_query("Explica artículo 25 del RGPD. Distingue fundamento y recomendaciones."))
        self.assertFalse(rag.direct_document_query("¿Qué establece el artículo 5 del RGPD y cómo se aplica?"))
        self.assertFalse(rag.direct_document_query("Compara el artículo 5 del RGPD y el artículo 5 de LFPDPPP."))

    def test_arco_retrieval_26(self):
        fragments=[row(i,f"Artículo {i}. Texto de prueba") for i in range(21,27)]
        data=rag.retrieve_context("Explica los derechos ARCO conforme a la LFPDPPP.",FakeCollection(fragments))
        self.assertEqual(set(str(f["metadata"]["articulo"]) for f in data["fragments"]),{str(i) for i in range(21,27)})

    def test_generated_unsupported_reference_still_rejected(self):
        f=article("RGPD",5,"Artículo 5. Principios.")
        with patch.object(rag,"stream_answer",return_value=iter(["RGPD, artículo 99."])):
            result=rag.ask("Explica el artículo 5 del RGPD.",FakeCollection([f]),mode="auto")
        self.assertFalse(result["citation_validation"]["valid"])
        self.assertEqual(result["citation_validation"]["invalid_references"][0]["article"],"99")
        self.assertEqual(result["verification_status"],"requiere_revision")

    def test_hybrid_scopes_the_annex_only(self):
        f=article("LFPDPPP",7,"Artículo 7. Salvo artículos 9 y 36.")
        with patch.object(rag,"stream_answer",return_value=iter(["Caso académico. Controles propuestos."])):
            prepared={"all_fragments":[CASE,f],"fragments":[CASE,f],"framework":"LFPDPPP"}
            rag.controlled_case(prepared,"Explica el caso de uso de consentimiento de LFPDPPP.")
        self.assertEqual(prepared["response_mode"],"hibrido_controlado")
        self.assertNotIn("artículos 9",prepared["citation_scope_text"])
        self.assertIn("artículos 9",prepared["official_evidence"])
        self.assertTrue(validate_citations(prepared["citation_scope_text"],prepared["sources"])["valid"])
        with patch.object(rag,"stream_answer",return_value=iter(["LFPDPPP, artículo 99."])):
            rag.controlled_case(prepared,"Explica el caso de uso de consentimiento de LFPDPPP.")
        self.assertTrue(prepared["practical_rejected"])

    def test_no_evidence_no_generation(self):
        with patch.object(rag,"stream_answer",side_effect=AssertionError("No generar")):
            r=rag.ask("¿Qué establece el artículo 999 de la LFPDPPP?",FakeCollection([]),mode="auto")
        self.assertFalse(r["sources"])
        self.assertIn("No se encontraron evidencias",r["answer"])

def replay(path):
    with zipfile.ZipFile(path) as z:
        name=next(n for n in z.namelist() if n.endswith("/detalles.jsonl") or n=="detalles.jsonl")
        rows=[json.loads(line) for line in z.read(name).decode("utf-8-sig").splitlines()]
    old_total=new_total=count=0
    for r in rows:
        a=r["resultado"]
        old=(a.get("citation_validation") or {}).get("summary",{}).get("referencias_no_validadas",0)
        old_total+=old
        new=old
        if a.get("response_mode") in ("extractivo","hibrido_controlado"):
            f=a["fragmentos_en_fuentes_respuesta"]
            scope=official_article_headings(f)
            if a["response_mode"]=="hibrido_controlado":
                scope=(a.get("practical_answer") or "")+"\n\n"+scope
            if scope.strip():
                result=validate_citations(scope,a["sources"],question=r["pregunta"]["pregunta"])
                new=result["summary"]["referencias_no_validadas"]
                mentions=audit_documentary_mentions(f)["total_menciones"]
                count+=mentions
                if new!=old: print(r["pregunta"]["id"],old,"->",new,"| menciones literales:",mentions)
        new_total+=new
    print("Reevaluación de alcance (respuestas históricas, sin generar):",len(rows),"consultas")
    print("Referencias no localizadas antes:",old_total,"| con separación de anexos:",new_total)
    print("Menciones documentales literales registradas:",count)
    print("NO es una ejecución nueva ni una validación semántica.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--zip-evaluacion");a=p.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RegressionTests))
    if not result.wasSuccessful(): raise SystemExit(1)
    if a.zip_evaluacion: replay(a.zip_evaluacion)
