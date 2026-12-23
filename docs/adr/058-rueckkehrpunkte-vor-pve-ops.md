# ADR-058 — Wiederherstellungspunkte vor Proxmox-Ops: die Grenze kann Snapshots anlegen und anwenden, aber keinen Container löschen

**Datum:** entschieden 12.09.2026, gebaut 14.09.2026
**Status:** gültig, gebaut.

## Kontext

Der einzige mutierende Proxmox-Op der Grenze war `pve.container.delete`. "Snapshot vor jedem mutierenden Op" traf genau ihn, und dort hilft ein Snapshot nicht: Proxmox entfernt beim Löschen eines Containers zuerst alle Volume-Snapshots und dann das Volume. Ein Wiederherstellungspunkt, der mit seinem Gast verschwindet, ist keiner.

Geplant war außerdem ein Op, der Gast-Konfiguration ändert und bei rotem Health-Gate selbst zurückrollt. Der braucht einen Wiederherstellungspunkt, den die Grenze selbst anlegen und anwenden kann.

## Entscheidung

- **`pve.container.delete` ist `verweigert`.** Der Executor ist entfernt.
- Die Grenze bekommt drei neue Ops: `pve.container.snapshot` (`confirm`), `pve.container.snapshots` (lesen, `frei`), `pve.container.restore` (Rollback auf einen eigenen Snapshot, `destruktiv-gate`).
- **Backup-Restore bleibt ein Runbook für Menschen** und wird dem Agenten nie als Operation angeboten.
- Die Matrix legt fest: höchstens 3 eigene Snapshots je Gast (Namensraum `grenze-<req_id>`), ältere eigene räumt die Grenze nach dem Anlegen ab, fremde fasst sie nie an. Keine neuen Snapshots, wenn der Storage-Pool über 70 % belegt ist.
- Der Inferenz-Container steht auf der Denylist und fällt vor der Proxmox-API. Die Proxmox-ACL `NoAccess` ist die zweite Schicht.

## Begründung

**Alles, woran ein Op sicher scheitern würde, wird vor der Rückfrage abgewiesen.** Die Grenze fragt Proxmox vor der Rückfrage, ob der Gast snapshotfähig ist, wie voll der Pool ist und ob der Rollback-Name ein eigener ist. Wer Rückfragen bestätigt, die danach doch scheitern, gewöhnt sich an, sie ungeprüft zu bestätigen.

Drei Einzelheiten wurden erst beim Bau sichtbar:

- ZFS rollt nur auf den jüngsten Snapshot zurück, LVM-thin auf jeden. Ein Wiederherstellungspunkt vor einem Rollback wäre auf ZFS jünger als das Ziel und machte den Rollback unmöglich. Die Grenze schließt das vor der Rückfrage aus.
- Beim Abräumen wird das Ziel eines Rollbacks geschützt. Ohne Schutz hätte die Grenze nach der Bestätigung genau den Snapshot gelöscht, auf den sie zurückrollen sollte. Ich habe das offline gefunden, bevor der Bau ausgerollt war.
- Ein Snapshot ist erst angelegt, wenn er in der Snapshot-Liste steht. Die UPID eines Proxmox-Tasks sagt, dass er läuft, nicht dass er gelungen ist.

## Verworfen

- **`vzdump` vor dem Löschen.** Ein Backup dauert lange, braucht viel Platz und ersetzt keinen Snapshot.
- **Den Snapshot-Namen vom Aufrufer nehmen.** Ein fremder Snapshot ließe sich als eigener tarnen und abräumen.
- **Eine eigene Liste snapshotfähiger Storage-Typen.** Sie wäre beim nächsten Storage-Typ unbemerkt falsch; die Antwort kommt deshalb von Proxmox.

## Grenze der Zusage

- Metadaten eines Thin-Pools laufen getrennt voll und sind über die API nicht sichtbar.
- Nicht zugesichert ist, dass ein Rollback den Dienst gesund macht oder dass Daten außerhalb des Gastes zurückkommen (Bind-Mounts, NAS, Änderungen außerhalb des Gastes).

## Prüfung

Ein Verifikations-Playbook prüft an einem Wegwerf-Gast das Anlegen, Abräumen und Anwenden von Snapshots, die Pool-Schwelle und einen fremden Snapshot-Namen. Jeder Fehlerfall wird dabei einmal erzwungen.
