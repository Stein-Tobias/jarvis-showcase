"""Klassenaufloesung der Agent-Grenze (Auszug).

Aus dem Dienst der Agent-Grenze herausgezogen: das Laden der Overrides mit
ihren Pruefungen und die Aufloesung der wirksamen Klasse. Die Logik ist die
des Originals; Kommentare und Fehlermeldungen sind sinngemaess gekuerzt, und
Zieltypen, die hier nicht gebraucht werden, fehlen.

Die wirksame Klasse eines Aufrufs ist `override[(op, kanonisches_ziel)]`,
sonst `ops[op]`. Ein Op, das die Matrix nicht kennt, wird abgewiesen.
"""

from __future__ import annotations

import re

KLASSE_FREI = "frei"
KLASSE_SELBSTTAETIG = "selbsttaetig"
KLASSE_CONFIRM = "confirm"
KLASSE_DESTRUKTIV = "destruktiv-gate"
KLASSE_VERWEIGERT = "verweigert"
KLASSEN_BEKANNT = {
    KLASSE_FREI,
    KLASSE_SELBSTTAETIG,
    KLASSE_CONFIRM,
    KLASSE_DESTRUKTIV,
    KLASSE_VERWEIGERT,
}

# Woher eine Klasse kam. Steht in jedem Audit-Eintrag: dieselbe Zeile
# `klasse: selbsttaetig` entstuende sonst aus einem Override wie aus einem
# geaenderten Op-Default, und die beiden haben verschiedene Rueckwege.
QUELLE_OVERRIDE = "override"
QUELLE_OP_DEFAULT = "op-default"

TARGET_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}:[A-Za-z0-9._-]{1,128}(/[A-Za-z0-9._-]{1,128})?$")

# Kanonische Formen. Eine VMID ohne fuehrende Null: `container:0900` waere
# sonst eine zweite Schreibweise von `container:900`.
CONTAINER_ID_RE = re.compile(r"^[1-9][0-9]{0,8}$")
REPO_KANON_RE = re.compile(r"^[a-z0-9._-]{1,128}/[a-z0-9._-]{1,128}$")
NODE_KANON_RE = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
HA_INSTANZ = "instanz"
HA_ENTITY_RE = re.compile(r"^[a-z][a-z0-9_]*\.[a-z0-9_]+$")

# Domains, fuer die der Executor eine Dienstliste mit Wertgrenzen hat.
HA_STEUERN = {"light": {"turn_on", "turn_off"}}


class MatrixFehler(Exception):
    """Unzulaessige Matrix. Folge: die Grenze startet nicht.

    Bewusst kein Warnhinweis und kein Ueberspringen des Eintrags: eine
    Grenze, die mit einer halb geladenen Policy laeuft, meldet gruen ueber
    einer anderen Menge als der gemeinten.
    """


def kanonisieren(target: str, aliase: dict[str, str]) -> str | None:
    """Namensform auf die kanonische Form abbilden.

    Rein tabellengestuetzt, keine Netzabfrage. FAIL CLOSED: eine Form ohne
    Tabelleneintrag, die nicht schon kanonisch ist, liefert None (= abweisen).
    Sonst waere jede unbekannte Schreibweise ein Weg an der Denylist vorbei.
    """
    typ, _, name = target.partition(":")
    # Repo-, Node- und HA-Ziele sind case-insensitiv. Ohne Normalisierung waere
    # die Grossschreibung eine zweite Schreibweise an der Denylist vorbei.
    if typ in ("repo", "node", "ha"):
        target, name = f"{typ}:{name.lower()}", name.lower()
    aufgeloest = aliase.get(target)
    if aufgeloest:
        return aufgeloest
    if typ == "container" and not CONTAINER_ID_RE.match(name):
        return None
    if typ == "repo" and not REPO_KANON_RE.match(name):
        return None
    if typ == "node" and not NODE_KANON_RE.match(name):
        return None
    # `ha:` kennt genau zwei Gestalten. Eine unverstandene Schreibweise
    # koennte am Domain-Praefix der Denylist vorbeilaufen.
    if typ == "ha" and name != HA_INSTANZ and not HA_ENTITY_RE.match(name):
        return None
    return target


def overrides_laden(matrix: dict) -> dict[tuple[str, str], str]:
    """`op_target_overrides` einlesen, kanonisieren und HART pruefen.

    Rueckgabe: {(op, kanonisches_ziel): klasse}.
    Eigene Funktion, damit ein Negativtest genau diesen Code fahren kann,
    ohne den Dienst zu starten.
    """
    ops: dict[str, str] = matrix.get("ops") or {}
    aliase: dict[str, str] = matrix.get("target_aliases") or {}
    deny_targets = set(matrix.get("denylist_targets") or [])
    deny_target_prefixes = list(matrix.get("denylist_target_prefixes") or [])
    artefakt_targets = set(matrix.get("denylist_artefakt_targets") or [])

    roh = matrix.get("op_target_overrides") or []
    if not isinstance(roh, list):
        raise MatrixFehler("op_target_overrides muss eine Liste von {op, target, klasse} sein")

    tabelle: dict[tuple[str, str], str] = {}
    for nr, eintrag in enumerate(roh, start=1):
        wo = f"op_target_overrides[{nr}]"
        if not isinstance(eintrag, dict):
            raise MatrixFehler(f"{wo}: kein Abbild")
        zuviel = set(eintrag) - {"op", "target", "klasse"}
        if zuviel:
            # Still ignorieren waere gefaehrlicher: der Autor glaubt dann, sein Feld wirke.
            raise MatrixFehler(f"{wo}: unbekannte Felder {sorted(zuviel)}")
        fehlend = {"op", "target", "klasse"} - set(eintrag)
        if fehlend:
            raise MatrixFehler(f"{wo}: Pflichtfelder fehlen: {sorted(fehlend)}")

        op, target_roh, klasse = str(eintrag["op"]), str(eintrag["target"]), str(eintrag["klasse"])

        # Op muss die Matrix kennen, sonst ist der Override beim naechsten
        # Umbenennen des Ops lautlos wirkungslos.
        if op not in ops:
            raise MatrixFehler(f"{wo}: Op {op!r} steht nicht in `ops`")

        # Kein Override auf ein `verweigert`-Op: sonst waere die Verweigerung
        # eine Voreinstellung statt einer Sperre.
        if ops[op] == KLASSE_VERWEIGERT:
            raise MatrixFehler(f"{wo}: Op {op!r} ist `verweigert`")

        # Ein unbekannter Klassenname faellt durch jede Fallunterscheidung
        # und wuerde ohne Rueckfrage ausgefuehrt.
        if klasse not in KLASSEN_BEKANNT:
            raise MatrixFehler(f"{wo}: Klasse {klasse!r} ist unbekannt")
        if klasse == KLASSE_VERWEIGERT:
            raise MatrixFehler(f"{wo}: `verweigert` gehoert in die Denylist, nicht in einen Override")

        if not TARGET_RE.match(target_roh):
            raise MatrixFehler(f"{wo}: Target {target_roh!r} verletzt <typ>:<name> oder enthaelt einen Glob")
        target = kanonisieren(target_roh, aliase)
        if target is None:
            raise MatrixFehler(f"{wo}: Target {target_roh!r} laesst sich nicht kanonisieren")

        # Die Denylist liegt vor der Klassenaufloesung. Ein Override dort waere
        # wirkungslos und wuerde beim Lesen das Gegenteil nahelegen.
        if target in deny_targets:
            raise MatrixFehler(f"{wo}: Ziel {target} steht in `denylist_targets`")
        for praefix in deny_target_prefixes:
            if target.startswith(praefix):
                raise MatrixFehler(f"{wo}: Ziel {target} traegt das gesperrte Praefix {praefix!r}")

        # Artefakt-Ziele nur `frei`: die Artefakt-Sperre liest in Stufe 2 den
        # Op-Default; ein Override koennte sie sonst umgehen.
        if target in artefakt_targets and klasse != KLASSE_FREI:
            raise MatrixFehler(f"{wo}: Ziel {target} ist ein gesperrtes Artefakt-Ziel")

        # ha.service.call: nur Domains mit Dienstliste, und nur `selbsttaetig`.
        # Die Eintraege SIND die Menge schaltbarer Entitaeten.
        if op == "ha.service.call":
            name = target.partition(":")[2]
            domain = name.split(".", 1)[0] if "." in name else ""
            if domain not in HA_STEUERN:
                raise MatrixFehler(f"{wo}: Domain {domain!r} hat keine Dienstliste")
            if klasse != KLASSE_SELBSTTAETIG:
                raise MatrixFehler(f"{wo}: ha.service.call nur als `selbsttaetig`")

        if (op, target) in tabelle:
            raise MatrixFehler(f"{wo}: ({op}, {target}) steht doppelt")
        tabelle[(op, target)] = klasse
    return tabelle


def klasse_fuer(
    ops: dict[str, str], overrides: dict[tuple[str, str], str], op: str, kanon_target: str
) -> tuple[str | None, str | None]:
    """Die wirksame Klasse und woher sie kommt.

    Das Ziel MUSS bereits kanonisiert sein. Wer ein rohes Ziel hereinreicht,
    verfehlt jeden Override-Schluessel lautlos.
    Rueckgabe (None, None): die Matrix kennt das Op nicht, default-deny.
    """
    klasse = overrides.get((op, kanon_target))
    if klasse is not None:
        return klasse, QUELLE_OVERRIDE
    klasse = ops.get(op)
    if klasse is None:
        return None, None
    return klasse, QUELLE_OP_DEFAULT
