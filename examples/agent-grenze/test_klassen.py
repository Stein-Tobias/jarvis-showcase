"""Tests fuer klassen.py. Aufruf: python3 -m unittest -v test_klassen.py

Je Pruefung in overrides_laden ein Fall, der sie ausloest, und ein Fall,
der zeigt, dass eine gueltige Matrix durchkommt. Ein Test, der nur gueltige
Eingaben prueft, waere auch gegen eine Funktion ohne jede Pruefung gruen.
"""

import copy
import unittest

from klassen import (
    KLASSE_CONFIRM,
    KLASSE_FREI,
    KLASSE_SELBSTTAETIG,
    QUELLE_OP_DEFAULT,
    QUELLE_OVERRIDE,
    MatrixFehler,
    kanonisieren,
    klasse_fuer,
    overrides_laden,
)

BASIS = {
    "ops": {
        "git.commit": "confirm",
        "git.push_force": "destruktiv-gate",
        "ha.service.call": "confirm",
        "pve.container.delete": "verweigert",
        "pve.container.status": "frei",
    },
    "target_aliases": {"container:proxy": "container:901"},
    "denylist_targets": ["container:900"],
    "denylist_target_prefixes": ["ha:lock.", "ha:light.keller"],
    "denylist_artefakt_targets": ["repo:owner/infra"],
    "op_target_overrides": [
        {"op": "git.commit", "target": "repo:owner/workspace", "klasse": "selbsttaetig"},
        {"op": "ha.service.call", "target": "ha:light.decke", "klasse": "selbsttaetig"},
    ],
}


def mit(*overrides, **felder):
    m = copy.deepcopy(BASIS)
    m["op_target_overrides"] = list(overrides)
    m.update(felder)
    return m


class GueltigeMatrix(unittest.TestCase):
    def test_laedt_und_kanonisiert(self):
        tab = overrides_laden(BASIS)
        self.assertEqual(
            tab,
            {
                ("git.commit", "repo:owner/workspace"): KLASSE_SELBSTTAETIG,
                ("ha.service.call", "ha:light.decke"): KLASSE_SELBSTTAETIG,
            },
        )

    def test_grossschreibung_wird_kanonisiert(self):
        tab = overrides_laden(mit({"op": "git.commit", "target": "repo:Owner/Workspace", "klasse": "selbsttaetig"}))
        self.assertIn(("git.commit", "repo:owner/workspace"), tab)


class Abweisungen(unittest.TestCase):
    def faellt(self, meldung, *overrides, **felder):
        """Der Fall muss an GENAU der benannten Pruefung fallen, nicht an irgendeiner."""
        with self.assertRaisesRegex(MatrixFehler, meldung):
            overrides_laden(mit(*overrides, **felder))

    def test_overrides_keine_liste(self):
        with self.assertRaisesRegex(MatrixFehler, "muss eine Liste"):
            overrides_laden(dict(BASIS, op_target_overrides={"git.commit": "frei"}))

    def test_eintrag_kein_abbild(self):
        self.faellt("kein Abbild", "git.commit repo:a/b frei")

    def test_unbekanntes_feld(self):
        self.faellt("unbekannte Felder", {"op": "git.commit", "target": "repo:a/b", "klasse": "frei", "notiz": "x"})

    def test_pflichtfeld_fehlt(self):
        self.faellt("Pflichtfelder fehlen", {"op": "git.commit", "target": "repo:a/b"})

    def test_unbekanntes_op(self):
        self.faellt("steht nicht in `ops`", {"op": "git.rebase", "target": "repo:a/b", "klasse": "frei"})

    def test_verweigertes_op_aufweichen(self):
        self.faellt("ist `verweigert`", {"op": "pve.container.delete", "target": "container:950", "klasse": "confirm"})

    def test_unbekannte_klasse(self):
        self.faellt("ist unbekannt", {"op": "git.commit", "target": "repo:a/b", "klasse": "auto"})

    def test_verweigert_als_override(self):
        self.faellt("gehoert in die Denylist", {"op": "git.commit", "target": "repo:a/b", "klasse": "verweigert"})

    def test_glob_im_ziel(self):
        self.faellt("verletzt", {"op": "git.commit", "target": "repo:*", "klasse": "frei"})

    def test_nicht_kanonisierbar(self):
        self.faellt(
            "nicht kanonisieren", {"op": "pve.container.status", "target": "container:unbekannt", "klasse": "frei"}
        )

    def test_fuehrende_null_ist_keine_zweite_schreibweise(self):
        self.faellt("nicht kanonisieren", {"op": "pve.container.status", "target": "container:0900", "klasse": "frei"})

    def test_ungueltige_ha_form(self):
        self.faellt(
            "nicht kanonisieren", {"op": "ha.service.call", "target": "ha:lightkeller", "klasse": "selbsttaetig"}
        )

    def test_gesperrtes_ziel(self):
        self.faellt("denylist_targets", {"op": "pve.container.status", "target": "container:900", "klasse": "frei"})

    # Licht-Ziele, damit nur die Praefix-Sperre faellt und nicht die Domain-Pruefung.
    def test_gesperrtes_praefix(self):
        self.faellt(
            "gesperrte Praefix", {"op": "ha.service.call", "target": "ha:light.keller_flur", "klasse": "selbsttaetig"}
        )

    def test_gesperrtes_praefix_in_grossschreibung(self):
        self.faellt(
            "gesperrte Praefix", {"op": "ha.service.call", "target": "ha:Light.Keller_Flur", "klasse": "selbsttaetig"}
        )

    def test_artefakt_nicht_frei(self):
        self.faellt("Artefakt", {"op": "git.commit", "target": "repo:owner/infra", "klasse": "selbsttaetig"})

    def test_ha_domain_ohne_dienstliste(self):
        self.faellt(
            "keine Dienstliste", {"op": "ha.service.call", "target": "ha:switch.pumpe", "klasse": "selbsttaetig"}
        )

    def test_ha_nur_selbsttaetig(self):
        self.faellt(
            "nur als `selbsttaetig`", {"op": "ha.service.call", "target": "ha:light.decke", "klasse": "confirm"}
        )

    def test_doppelt(self):
        e = {"op": "git.commit", "target": "repo:a/b", "klasse": "frei"}
        self.faellt("doppelt", e, dict(e, target="repo:A/B"))


class WirksameKlasse(unittest.TestCase):
    def setUp(self):
        self.tab = overrides_laden(BASIS)

    def test_override_gewinnt(self):
        self.assertEqual(
            klasse_fuer(BASIS["ops"], self.tab, "git.commit", "repo:owner/workspace"),
            (KLASSE_SELBSTTAETIG, QUELLE_OVERRIDE),
        )

    def test_anderes_ziel_behaelt_default(self):
        self.assertEqual(
            klasse_fuer(BASIS["ops"], self.tab, "git.commit", "repo:owner/other"), (KLASSE_CONFIRM, QUELLE_OP_DEFAULT)
        )

    def test_override_dehnt_sich_nicht_auf_andere_ops_aus(self):
        self.assertEqual(
            klasse_fuer(BASIS["ops"], self.tab, "git.push_force", "repo:owner/workspace"),
            ("destruktiv-gate", QUELLE_OP_DEFAULT),
        )

    def test_unbekanntes_op_ist_default_deny(self):
        self.assertEqual(klasse_fuer(BASIS["ops"], self.tab, "git.rebase", "repo:owner/workspace"), (None, None))

    def test_alias_fuehrt_auf_kanonisches_ziel(self):
        self.assertEqual(kanonisieren("container:proxy", BASIS["target_aliases"]), "container:901")
        self.assertEqual(
            klasse_fuer(BASIS["ops"], self.tab, "pve.container.status", "container:901"),
            (KLASSE_FREI, QUELLE_OP_DEFAULT),
        )


if __name__ == "__main__":
    unittest.main()
