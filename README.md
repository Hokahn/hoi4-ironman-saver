# HOI4 Ironman Saver

Sichert die Ironman-Spielstände von Hearts of Iron IV automatisch, zeigt sie übersichtlich an und lädt einen älteren Stand mit einem Klick.

**Download:** `HOI4IronmanSaver.exe` unter *Releases*, in einen eigenen Ordner legen und starten. Windows SmartScreen warnt eventuell, weil die Datei nicht signiert ist: „Weitere Informationen“ → „Trotzdem ausführen“.

## Benutzung

1. `HOI4IronmanSaver.exe` starten, **bevor** du HOI4 spielst, und offen lassen (minimieren genügt). Einfacher: Haken bei **Mit Windows starten** setzen, dann läuft es ab der Anmeldung minimiert mit.
2. Links stehen deine Ironman-Spiele, ein Ordner pro Spiel, mit Land, neuestem Stand und der Spielversion, mit der gespeichert wurde. Rechts die Stände des gewählten Spiels, oben als Zeitleiste über die Ingame-Jahre.
3. Stand auswählen, dann **Laden und HOI4 starten** (oder Doppelklick). HOI4 muss dafür beendet sein. Der aktuelle Stand wird vorher noch gesichert.
4. **Strg+Alt+S** (auch mitten im Spiel): Der zuletzt gespeicherte Ironman-Stand wird kopiert und mit ★ markiert. Ein kurzer Ton bestätigt es.

Markierte Stände werden nie automatisch gelöscht. Mit **★ Markieren an/aus** kannst du jeden Stand markieren oder die Markierung entfernen.

## Einstellungen

| Einstellung | Standard |
|---|---|
| Stände je Spiel (markierte zählen nicht) | 20 |
| Abstand in Ingame-Monaten (0 = jede Speicherung) | 1 |
| Tastenkombination: „Ändern …“ klicken und die gewünschten Tasten drücken | Strg+Alt+S |
| Backup-Ordner | `C:\Users\<Name>\HOI4 Ironman Backups` |

Lege den Backup-Ordner nicht in OneDrive, denn jeder Stand ist 40–120 MB gross.

## Gut zu wissen

- Überwacht werden `Dokumente\Paradox Interactive\Hearts of Iron IV\save games` und die Steam-Cloud-Ordner. Nur Ironman-Stände werden gesichert.
- Das Programm kann nur sichern, was HOI4 auf die Festplatte schreibt. Bei Ironman ist das die automatische Speicherung (Intervall im Spiel unter *Einstellungen → Autosave*) und das Speichern beim Beenden. Stell das Autosave im Spiel auf **monatlich**, damit „1 Ingame-Monat“ greift. Auch die Tastenkombination sichert den zuletzt geschriebenen Stand, nicht den Moment auf dem Bildschirm.
- Wird nach dem Laden ein älterer Stand weitergespielt, sichert das Programm die neue Linie ab der ersten Speicherung mit.
- Bei Cloud-Spielständen kann Steam beim Start nach einem Konflikt fragen. Wähle dann die **lokalen** Dateien.
- Buchstaben und Zahlen gehen nur zusammen mit Strg, Alt oder Win, F-Tasten auch allein. Ist eine Kombination schon von einem anderen Programm belegt, meldet sich das Programm.
- Im Hintergrund schont es Ressourcen: Solange HOI4 nicht läuft, schaut es nur einmal pro Minute nach, ob das Spiel gestartet wurde. Erst dann überwacht es die Spielstände, und nach dem Beenden noch 2–3 Minuten weiter, damit auch der Stand beim Beenden gesichert wird. Unten rechts im Fenster steht, ob es gerade ruht oder überwacht.
- Das Programm läuft nur einmal. Ein zweiter Start holt das offene Fenster nach vorne.
- Wird die .exe verschoben, passt sich der Autostart beim nächsten Start selbst an.
- Die Einstellungen liegen in `%APPDATA%\HOI4IronmanSaver\einstellungen.json`.

## Aus dem Quellcode

Python 3.10+ genügt, es werden keine Zusatzpakete gebraucht: Doppelklick auf `IronmanSaver.pyw`. Selbsttest: `python IronmanSaver.pyw --test`. Die .exe baust du mit `build_exe.bat`.

## Lizenz

[MIT](LICENSE). Hearts of Iron IV ist eine Marke von Paradox Interactive; dieses Programm ist ein inoffizielles Fan-Werkzeug.
