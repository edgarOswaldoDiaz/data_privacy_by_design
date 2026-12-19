"""Pruebas autónomas para reglas de evaluación; no usan el índice ni el LLM."""
import json
import re
import unittest
from pathlib import Path
from evaluar_rag import score, summary, match, PILOT, lexical
from resumir_revision import calculate, FIELDS

BANK=json.loads(Path(__file__).with_name("banco_50_rag.json").read_text(encoding="utf-8"))["preguntas"]
def q(id_): return next(c for c in BANK if c["id"]==id_)
def source(article,id_="id",framework="LFPDPPP",origin="fuentes_oficiales"):
    return {"id":id_,"framework":framework,"article":article,"origin":origin}
class Tests(unittest.TestCase):
    def test_bank(self):
        self.assertEqual(len(BANK),50)
        self.assertEqual(len({x["id"] for x in BANK}),50)
        self.assertEqual(len({x["pregunta"] for x in BANK}),50)
        self.assertTrue(set(PILOT)<={x["id"] for x in BANK})
        self.assertEqual(sum(x["negativa"] for x in BANK),2)
        for c in BANK:
            self.assertTrue(c["objetivos"] and c["criterio_revision"])
            for t in c["objetivos"]:
                if "path_regex" in t: re.compile(t["path_regex"])
            for p in c["conceptos"]: re.compile(p)
    def test_correct_article(self):
        r,d=score(q("P01"),[source("5")],[],[source("5")])
        self.assertEqual(r["cobertura_recuperacion"],1)
        self.assertEqual(r["estado_recuperacion"],"objetivos_recuperados")
        self.assertIsNone(r["cobertura_fuentes_respuesta"])
    def test_incorrect_framework(self):
        r,d=score(q("P01"),[source("5",framework="RGPD")],[],[source("5")])
        self.assertEqual(r["cobertura_recuperacion"],0)
    def test_wrong_origin(self):
        r,d=score(q("P01"),[source("5",origin="repositorio")],[],[source("5")])
        self.assertEqual(r["cobertura_recuperacion"],0)
    def test_absent_in_index(self):
        r,d=score(q("P01"),[],[],[])
        self.assertEqual(r["estado_recuperacion"],"objetivos_no_indexados")
        self.assertIsNone(summary([r])["cobertura_objetivos_macro_completamente_indexadas"])
    def test_negative(self):
        r,d=score(q("P49"),[],[],[],{"answer":"No se encontraron evidencias relevantes"})
        self.assertEqual(r["control_negativo"],"abstencion_textual_detectada")
        self.assertIsNone(r["cobertura_recuperacion"])
        r,d=score(q("P49"),[],[],[source("9999")])
        self.assertEqual(r["control_negativo"],"no_evaluable_objetivo_existe_en_indice")
    def test_practical_answer_not_appendix(self):
        r,d=score(q("P08"),[],[],[],{"answer":"comprafacil duplicados ARCO transferencia evidencia","practical_answer":"caso no especificado"})
        self.assertEqual(r["conceptos_en_respuesta"],0)
    def test_citations_remission_separate(self):
        r,d=score(q("P01"),[source("5")],[source("5")],[source("5")],{"answer":"principios","citation_validation":{"summary":{"referencias_validas":1,"remisiones_documentadas":2,"referencias_no_validadas":1,"total_referencias":4}}})
        self.assertEqual(r["proporcion_citas_directas_localizadas"],0.5)
        self.assertEqual(summary([r])["remisiones_documentadas"],2)
    def test_path_normalization(self):
        self.assertTrue(match({"source":"assets\\LFPDPPP–México_casodeuso.md"},{"path_regex":r"lfpdppp.*mexico_casodeuso\.md"}))
    def test_human(self):
        row={"id":"P01","revisor":"revisor",**dict.fromkeys(FIELDS,"2")}
        pending={"id":"P02","revisor":"",**dict.fromkeys(FIELDS,"")}
        data=calculate([row,pending])
        self.assertEqual(data["puntaje_global_sobre_100"],100)
        self.assertEqual(data["pendientes"],["P02"])
if __name__=="__main__": unittest.main(verbosity=2)
