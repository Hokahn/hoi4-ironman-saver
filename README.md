# HOI4 Ironman Saver

Sichert die Ironman-Spielstände von Hearts of Iron IV automatisch, zeigt sie übersichtlich an und lädt einen älteren Stand mit einem Klick.

**Download:** `HOI4IronmanSaver.exe` unter *Releases*, in einen eigenen Ordner legen und starten. Windows SmartScreen warnt eventuell, weil die Datei nicht signiert ist: „Weitere Informationen“ → „Trotzdem ausführen“.

## Benutzung

1. `HOI4IronmanSaver.exe` starten, **bevor** du HOI4 spielst. Einfacher: Haken bei **Mit Windows starten** setzen, dann läuft es ab der Anmeldung unauffällig mit, als Symbol neben der Uhr.
2. Links stehen deine Ironman-Spiele, ein Ordner pro Spiel, mit Land, neuestem Stand, wann zuletzt gespeichert wurde und der Spielversion. Das zuletzt gespielte Spiel steht oben. Bei jedem Stand steht auch, wann (Datum und Uhrzeit) HOI4 ihn erstellt hat. Rechts die Stände des gewählten Spiels, oben als Zeitleiste über die Ingame-Jahre.
3. Stand auswählen, dann **Laden und HOI4 starten** (oder Doppelklick). HOI4 muss dafür beendet sein. Der aktuelle Stand wird vorher noch gesichert.
4. **Strg+Alt+S** (auch mitten im Spiel): Der zuletzt gespeicherte Ironman-Stand wird kopiert und mit ★ markiert. Ein Ton und eine Windows-Benachrichtigung bestätigen es.

Weitere Knöpfe:

- **★ Markieren**: Markierte Stände werden nie automatisch gelöscht.
- **Notiz …**: Kurzer Text pro Stand, etwa „vor Barbarossa“. Die Suche findet auch Notizen.
- **Löschen**: Verschiebt einen Stand in den Papierkorb.
- **Archivieren**: Blendet ein fertiges Spiel aus („Archivierte zeigen“ holt es zurück).
- **Spiel entfernen**: Alle Stände eines Spiels kommen in den Papierkorb. Der Spielstand im Spielordner bleibt. Spielst du das Spiel wieder, wird es wieder gesichert.
- **☾ / ☀**: Dunkle oder helle Darstellung.

## So erkennt es Ironman-Stände

1. An der Ironman-Kennung in der Datei, im Binär- und im Textformat (Spieleinstellung „Speicherformat“).
2. Am Dateinamen: Jeder Spielstand, dessen Name eines der Stichworte aus den Einstellungen enthält (Standard: „ironman“), wird ebenfalls gesichert.
3. Ändert Paradox das Dateiformat so stark, dass Datum und Land nicht mehr lesbar sind, wird ein passend benannter Stand trotzdem gesichert, dann bei jeder Speicherung und benannt nach der echten Uhrzeit.

## Spielversion

Ironman-Stände lassen sich meist nur mit der HOI4-Version laden, mit der sie gespeichert wurden. Das Programm liest die installierte Version und zeigt ⚠ bei Ständen aus einer anderen Version. Beim Laden erklärt es, wie man in Steam die passende alte Version wählt (Bibliothek → Rechtsklick auf Hearts of Iron IV → Eigenschaften → Betas).

## Einstellungen

| Einstellung | Standard |
|---|---|
| Stände je Spiel (markierte zählen nicht) | 20 |
| Abstand in Ingame-Monaten (0 = jede Speicherung) | 1 |
| Tastenkombination: „Ändern …“ klicken und die gewünschten Tasten drücken | Strg+Alt+S |
| Darstellung: wie Windows, hell oder dunkel | wie Windows |
| Auch sichern, wenn der Dateiname enthält (mehrere mit Komma) | ironman |
| Neue Stände gepackt speichern | an |
| Beim Schliessen und Minimieren neben der Uhr weiterlaufen | an |
| Backup-Ordner | `C:\Users\<Name>\HOI4 Ironman Backups` |

Gepackt ist ein Stand etwa 7-mal kleiner (56 MB → 7 MB), Packen und Entpacken dauern unter einer Sekunde. Mit **Bestehende jetzt packen** werden Stände aus älteren Versionen nachträglich gepackt. Unten im Fenster steht, wie viel Platz alle Backups belegen.

## Gut zu wissen

- Erkannt werden Ironman-Stände im Binär- und im Textformat (Spieleinstellung „Speicherformat“). Überwacht werden `Dokumente\Paradox Interactive\Hearts of Iron IV\save games` und die Steam-Cloud-Ordner. Nur Ironman-Stände werden gesichert.
- Im Hintergrund schont es Ressourcen: Solange HOI4 nicht läuft, schaut es nur einmal pro Minute nach, ob das Spiel gestartet wurde. Erst dann überwacht es die Spielstände, und nach dem Beenden noch 2–3 Minuten weiter, damit auch der Stand beim Beenden gesichert wird. Unten rechts im Fenster steht, ob es gerade ruht oder überwacht.
- Das Programm kann nur sichern, was HOI4 auf die Festplatte schreibt. Bei Ironman ist das die automatische Speicherung (Intervall im Spiel unter *Einstellungen → Autosave*) und das Speichern beim Beenden. Stell das Autosave im Spiel auf **monatlich**, damit „1 Ingame-Monat“ greift. Auch die Tastenkombination sichert den zuletzt geschriebenen Stand, nicht den Moment auf dem Bildschirm.
- Wird nach dem Laden ein älterer Stand weitergespielt, sichert das Programm die neue Linie ab der ersten Speicherung mit.
- Bei Cloud-Spielständen kann Steam beim Start nach einem Konflikt fragen. Wähle dann die **lokalen** Dateien.
- Im Vollbild zeigt Windows Benachrichtigungen oft erst nach dem Spiel (Fokus-Assistent). Der Ton kommt trotzdem sofort.
- Buchstaben und Zahlen gehen als Tastenkombination nur zusammen mit Strg, Alt oder Win, F-Tasten auch allein. Ist eine Kombination schon belegt, meldet sich das Programm.
- Das Programm läuft nur einmal. Ein zweiter Start holt das Fenster nach vorne. Beenden: Rechtsklick auf das Symbol neben der Uhr → Beenden.
- Wird die .exe verschoben, passt sich der Autostart beim nächsten Start selbst an.
- Die Einstellungen liegen in `%APPDATA%\HOI4IronmanSaver\einstellungen.json`.

## Aus dem Quellcode

Python 3.10+ genügt, es werden keine Zusatzpakete gebraucht: Doppelklick auf `IronmanSaver.pyw`. Selbsttest: `python IronmanSaver.pyw --test`. Die .exe baust du mit `build_exe.bat`.

## Lizenz

[MIT](LICENSE). Hearts of Iron IV ist eine Marke von Paradox Interactive; dieses Programm ist ein inoffizielles Fan-Werkzeug.
