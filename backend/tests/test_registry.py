import json
import tempfile
import unittest
from pathlib import Path

from hearth.registry import module_finden

PROJEKT_MODULE = Path(__file__).resolve().parents[2] / "modules"


def _modul(wurzel: Path, ordner: str, manifest: dict | str | None, backend: str | None = None) -> None:
    d = wurzel / ordner
    d.mkdir(parents=True)
    if manifest is not None:
        text = manifest if isinstance(manifest, str) else json.dumps(manifest)
        (d / "module.json").write_text(text, encoding="utf-8")
    if backend is not None:
        (d / "backend").mkdir()
        (d / "backend" / "__init__.py").write_text(backend, encoding="utf-8")


class Registry(unittest.TestCase):
    def setUp(self):
        self.wurzel = Path(tempfile.mkdtemp())

    def test_sortierung_und_felder(self):
        _modul(self.wurzel, "beta", {"id": "beta", "name": "Beta", "position": 20})
        _modul(self.wurzel, "alpha", {"id": "alpha", "name": "Alpha", "position": 30, "stand": "geplant", "farbe": "x"})
        _modul(self.wurzel, "ohnemanifest", None)
        module = module_finden(self.wurzel)
        self.assertEqual([m.id for m in module], ["beta", "alpha"])
        self.assertEqual(module[1].stand, "geplant")
        self.assertEqual(module[1].extra, {"farbe": "x"})
        self.assertTrue(all(m.fehler is None for m in module))

    def test_kaputte_module_stoppen_den_rest_nicht(self):
        _modul(self.wurzel, "gut", {"id": "gut", "name": "Gut"}, backend="router = 'ein Router'\n")
        _modul(self.wurzel, "json", "{kaputt")
        _modul(self.wurzel, "falsch", {"id": "anders", "name": "X"})
        _modul(self.wurzel, "mehr", {"id": "mehr", "name": "Reserviert"})
        _modul(self.wurzel, "absturz", {"id": "absturz", "name": "Absturz"}, backend="raise RuntimeError('kaputt')\n")
        _modul(self.wurzel, "stand", {"id": "stand", "name": "X", "stand": "vielleicht"})
        with self.assertLogs("hearth.registry", level="ERROR"):
            module = {m.id: m for m in module_finden(self.wurzel)}
        self.assertIsNone(module["gut"].fehler)
        self.assertEqual(module["gut"].router, "ein Router")
        for mid in ("json", "falsch", "mehr", "absturz", "stand"):
            self.assertIsNotNone(module[mid].fehler, mid)
        self.assertIn("kaputt", module["absturz"].fehler)

    def test_fehlender_ordner(self):
        with self.assertLogs("hearth.registry", level="WARNING"):
            self.assertEqual(module_finden(self.wurzel / "gibtsnicht"), [])

    def test_module_im_projekt_sind_gueltig(self):
        module = module_finden(PROJEKT_MODULE)
        self.assertEqual([m.id for m in module], ["kalender", "essen", "einkauf", "haushalt", "verteilung", "wetter"])
        self.assertTrue(all(m.fehler is None for m in module), [m.fehler for m in module])


if __name__ == "__main__":
    unittest.main()
