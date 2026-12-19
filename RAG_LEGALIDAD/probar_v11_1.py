"""Pruebas sin red ni escritura en ChromaDB. Opcional: --export consulta_rag.json."""
import argparse
import json
import re
import sys
import types
import unittest
from unittest.mock import patch

# Permite verificar las pruebas en un entorno sin requests (no se usa red).
try:
    import requests
except ModuleNotFoundError:
    sys.modules["requests"] = types.SimpleNamespace(Session=lambda: object())

import rag
from case_matrix import ROWS, build_matrix, applicable
from citation_validator import validate_citations

QUESTION = ("Explica el caso de uso documentado de LFPDPPP: LFPDPPP–México_casodeuso.md. "
            "Identifica escenario, riesgos, fundamento, acciones, controles y evidencias propuestas. "
            "Distingue fuente oficial y caso académico.")
CASE = {"id": "case_mock", "content": ("Caso académico ficticio CompraFácil México. Comercio electrónico. "
       "Auditoría interna. Bases de datos duplicadas. Conservación de información innecesaria. "
       "Ausencia de procedimientos para atender solicitudes de derechos ARCO. Empleados con acceso a información "
       "innecesaria. Falta de documentación sobre transferencias a proveedores."),
        "metadata": {"normativa": "LFPDPPP", "origen": "repositorio", "tipo_documento": "caso_uso",
                     "source": "assets\\LFPDPPP–México_casodeuso.md", "jurisdiccion": "México", "chunk": 0}, "distance": None}

def row(num, body):
    return {"id": "official_mock_" + str(num), "content": body, "distance": None,
            "metadata": {"normativa": "LFPDPPP", "origen": "fuentes_oficiales", "tipo_documento": "marco_normativo",
                         "articulo": str(num), "parte_articulo": 1, "chunk": int(num),
                         "source": "fuentes_oficiales/MEXICO/LFPDPPP_2025_DOF.md", "jurisdiccion": "México"}}

def synthetic_official():
    anchors = {}
    for _, conditions, *_ in ROWS:
        for num, phrases in conditions.items():
            anchors.setdefault(num, []).extend(phrases)
    return [row(num, f"Artículo {num}. " + "; ".join(phrases)) for num, phrases in anchors.items()]

OFFICIAL = synthetic_official()

class FakeCollection:
    def __init__(self, rows):
        self.rows = rows
    def get(self, where=None, include=None):
        def matches(m, w):
            if not w: return True
            if "$and" in w: return all(matches(m, x) for x in w["$and"])
            return all(m.get(k) in v["$in"] if isinstance(v, dict) and "$in" in v else m.get(k) == v
                       for k, v in w.items())
        rows = [f for f in self.rows if matches(f["metadata"], where)]
        return {"ids": [f["id"] for f in rows], "documents": [f["content"] for f in rows],
                "metadatas": [f["metadata"] for f in rows]}
    def count(self):
        return len(self.rows)

class MatrixTests(unittest.TestCase):
    def test_auto_matrix_no_inference_and_scope(self):
        col = FakeCollection([CASE] + OFFICIAL)
        with patch.object(rag, "stream_answer", side_effect=AssertionError("no generacion")), patch.object(rag, "get_embedding", side_effect=AssertionError("no embedding")):
            r = rag.ask(QUESTION, col, mode="auto")
        self.assertEqual(r["response_mode"], "documental_matriz")
        self.assertIsNone(r["generation_model"])
        self.assertEqual(r["metrics"]["generation_seconds"], 0)
        self.assertEqual(len(r["case_matrix"]), 8)
        self.assertTrue(r["citation_validation"]["valid"], r["citation_validation"])
        self.assertEqual(r["citation_validation"]["summary"]["referencias_validas"], len(OFFICIAL))
        self.assertEqual(len(r["sources"]), len(OFFICIAL) + 1)
        self.assertFalse(any(s["included_in_generation_prompt"] for s in r["sources"]))
        self.assertEqual(r["verification_status"], "referencias_comprobadas_no_certificacion_juridica")
        self.assertEqual(col.count(), len(OFFICIAL) + 1)
        self.assertIn("ARCO", r["practical_answer"])

    def test_missing_or_mismatched_article_omits_rows(self):
        for modified in ([f for f in OFFICIAL if f["metadata"]["articulo"] != "18"],
                         [row(18,"texto que no corresponde") if f["metadata"]["articulo"] == "18" else f for f in OFFICIAL]):
            r = rag.ask(QUESTION, FakeCollection([CASE] + modified), mode="fast")
            self.assertEqual(r["matrix_validation"]["status"], "cobertura_parcial")
            self.assertNotIn("Seguridad y confidencialidad", [x["tema"] for x in r["case_matrix"]])
            self.assertEqual(r["verification_status"], "requiere_revision")

    def test_no_case_identity_wont_use_catalog(self):
        other = {**CASE, "metadata": {**CASE["metadata"], "source": "assets/otro.md"}}
        self.assertFalse(applicable(QUESTION,[other],"LFPDPPP"))
        self.assertFalse(applicable(QUESTION,[CASE],"RGPD"))
        self.assertFalse(applicable(QUESTION+" Solo el aviso.",[CASE],"LFPDPPP"))

    def test_deep_uses_model_only_for_summary(self):
        def fake_stream(prompt):
            self.assertNotIn("Matriz de aplicación propuesta", prompt)
            self.assertEqual(rag._run.get()["num_predict"],300)
            yield "Escenario académico de comercio electrónico."
        with patch.object(rag,"stream_answer",fake_stream):
            r=rag.ask(QUESTION,FakeCollection([CASE]+OFFICIAL),mode="deep")
        self.assertEqual(r["response_mode"],"hibrido_matriz")
        self.assertEqual(r["generation_model"],"qwen3:8b")
        self.assertEqual(sum(s["included_in_generation_prompt"] for s in r["sources"]),1)

    def test_direct_article_unchanged(self):
        with patch.object(rag, "stream_answer", side_effect=AssertionError("no generacion")):
            r=rag.ask("Que establece el articulo 5 de la LFPDPPP?",FakeCollection(OFFICIAL),mode="auto")
        self.assertEqual(r["response_mode"],"extractivo")
        self.assertTrue(r["citation_validation"]["valid"])

    def test_remision_rgpd(self):
        sources=[{"framework":"RGPD","article":"25","origin":"fuentes_oficiales"}]
        context="[EVIDENCIA 1]\nNormativa: RGPD\nArtículo: 25\nOrigen: fuentes_oficiales\nContenido:\nPodrá utilizarse un mecanismo de certificación aprobado con arreglo al artículo 42."
        v=validate_citations("RGPD, artículo 25. RGPD, artículo 42.",sources,context=context)
        self.assertTrue(v["valid"])
        self.assertEqual(len(v["cross_references"]),1)

    def test_stream_metrics(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def raise_for_status(self): pass
            def iter_lines(self,**kwargs):
                yield json.dumps({"message":{"content":"hola"},"done":False})
                yield json.dumps({"done":True,"done_reason":"stop","eval_count":50,"eval_duration":2_000_000_000,"prompt_eval_count":10})
        class HTTP:
            def post(self,*args,**kwargs):
                assert kwargs["json"]["think"] is False
                return Response()
        profile={"model":"llama3.2:3b","num_predict":100}
        token=rag._run.set(profile)
        try:
            with patch.object(rag,"_HTTP",HTTP()):
                self.assertEqual("".join(rag.stream_answer("test")),"hola")
            self.assertEqual(profile["tokens_per_second"],25)
            self.assertTrue(profile["stream_complete"])
        finally:
            rag._run.reset(token)

    def test_explicit_case_filename(self):
        other={**CASE,"metadata":{**CASE["metadata"],"source":"assets/otro.md"}}
        with patch.object(rag, "semantic_query", side_effect=AssertionError("no busqueda")):
            self.assertEqual(rag.select_case(None,QUESTION,"LFPDPPP",[CASE,other],None),[CASE])

def export_test(path):
    # El export contiene los artículos agrupados; no reproduce los chunks originales
    # ni el documento académico. Se emplea solo para verificar anclas del catálogo.
    with open(path,encoding="utf-8-sig") as fh: export=json.load(fh)
    parts=re.split(r"\*\*LFPDPPP, artículo (\d+)\*\*",export["official_evidence"])
    evidence=[row(parts[i], parts[i+1]) for i in range(1,len(parts),2)]
    matrix,status=build_matrix(evidence)
    print("Anclas del fundamento exportado:", status["filas"], "/", status["filas_previstas"])
    if status["filas_omitidas"]:
        print(status["filas_omitidas"])
        raise SystemExit(1)
    assert len(matrix)==8

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--export")
    args=p.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MatrixTests))
    if not result.wasSuccessful(): raise SystemExit(1)
    if args.export: export_test(args.export)
