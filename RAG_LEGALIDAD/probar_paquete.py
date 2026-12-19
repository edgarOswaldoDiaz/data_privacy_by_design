"""Pruebas del verificador y empaquetador, sin abrir la base real ni Ollama."""
import hashlib
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from preparar_demo import verify_index, package_index, COLLECTION

class PackageTests(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); db=root/"db"; db.mkdir()
            f=db/"chroma.sqlite3"
            with sqlite3.connect(f) as conn:
                conn.executescript("CREATE TABLE collections(id TEXT,name TEXT,dimension INTEGER);"
                                   "CREATE TABLE segments(id TEXT,scope TEXT,collection TEXT);"
                                   "CREATE TABLE embeddings(segment_id TEXT,embedding_id TEXT);")
                conn.execute("INSERT INTO collections VALUES ('c',?,768)",(COLLECTION,))
                conn.execute("INSERT INTO segments VALUES ('s','METADATA','c')")
                conn.executemany("INSERT INTO embeddings VALUES ('s',?)",[("b",),("a",)])
            (db/"index").mkdir(); (db/"index"/"data.bin").write_bytes(b"test")
            digest=hashlib.sha256(b"a\nb").hexdigest()
            before=f.read_bytes()
            self.assertEqual(verify_index(db,2,digest)["fragmentos"],2)
            with self.assertRaises(RuntimeError): verify_index(db)  # no es la base evaluada
            dest=root/"demo.zip"
            package_index(db,dest,2,digest)
            with zipfile.ZipFile(dest) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(z.read("chroma_db/chroma.sqlite3"),before)
                self.assertEqual(z.read("chroma_db/index/data.bin"),b"test")
                self.assertIn("manifest_indice.json",z.namelist())
            self.assertEqual(f.read_bytes(),before)
            with self.assertRaises(FileExistsError): package_index(db,dest,2,digest)
            (db/"chroma.sqlite3-wal").write_bytes(b"abierto")
            with self.assertRaises(RuntimeError): verify_index(db,2,digest)

if __name__=="__main__":
    unittest.main(verbosity=2)
