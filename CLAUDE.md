# Für KI-Assistenten

Der Nutzer hat dir diesen Ordner gegeben, damit du Pixelstudio 2D auf seinem Windows-PC einrichtest. Lies [EINRICHTEN.md](EINRICHTEN.md) und führ die Schritte dort selbst aus. Der Nutzer muss nichts von Python oder Modellen verstehen. Antworte in seiner Sprache.

## Regeln

- Frag vor jedem großen Download einmal: was, wie groß, welche Lizenz.
- Es ist absichtlich kein Textmodell voreingestellt. Schlag eins vor, das zur Grafikkarte passt, und lass den Nutzer entscheiden.
- Trag keine Schlüssel, Namen oder Kanaldaten in Dateien ein, die Git verfolgt.
- Behaupte nie, etwas laufe, wenn `einrichten.py pruefen` nicht `"bereit": true` zeigt und noch kein Testvideo entstanden ist.

## Am Code arbeiten

Nutzer dürfen dich bitten, das Programm zu erweitern oder zu verbessern. Ändere nur, was dafür nötig ist, lass danach die Tests laufen und sag ehrlich, was du nicht prüfen konntest.

- `Programm/zentrale.py` ist der lokale Server mit Warteschlange. Weitere Dateien stehen in der Tabelle im README.
- Will der Nutzer etwas erweitern oder verbessern, setz es direkt um. Frag nur nach, wenn sein Wunsch mehrere Lösungen zulässt, die sich deutlich unterscheiden.
- Ändere nur, was für den Auftrag nötig ist, und lass danach alle Tests laufen. Sag ehrlich, was du nicht testen konntest.
- Rendere kein ganzes Video ungefragt. Biete lieber eine einzelne Szene als Probe an.
- Tests: jede Datei in `Programm/tests` einzeln mit Python starten. Sie brauchen weder Grafikkarte noch Modelle.
- Ein neuer Stil besteht aus einem Eintrag in `Programm/stile.py` und einem Drehbuch in `Programm/drehbuecher.py`.
