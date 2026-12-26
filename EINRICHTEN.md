# Einrichten

Diese Anleitung ist so geschrieben, dass ein KI-Assistent mit Zugriff auf den PC sie selbst abarbeiten kann. Von Hand geht es genauso.

Im Paket sind keine Modelle, keine Schlüssel und keine persönlichen Einstellungen. Alles wird beim Einrichten geladen und bleibt auf dem PC des Nutzers.

## 1. Python-Umgebung

In einer Eingabeaufforderung im Ordner `Programm`:

```
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
echo OK>.venv\ready
```

Fehlt Python 3.12: `winget install -e --id Python.Python.3.12 --scope user`

Alle weiteren Befehle laufen im Ordner `Programm` mit `.venv\Scripts\python.exe`.

## 2. Prüfen

```
.venv\Scripts\python.exe einrichten.py pruefen
```

Die Ausgabe ist JSON. `fehlt` nennt, was noch nötig ist, `grafikkarte` und `platz_frei_gb` helfen bei der Auswahl.

## 3. Laden

Nur das laden, was unter `fehlt` steht. Jeder Schritt darf wiederholt werden.

| Schritt | Befehl hinter `einrichten.py` | Größe |
|---|---|---|
| Stimme | `laden stimme` | 2,9 GB |
| Text-Engine (llama.cpp) | `laden textengine` | bis 0,7 GB |
| Textmodell | `laden text --repo NAME/REPO --datei MODELL.gguf` | je nach Wahl |
| Bild-Engine (ComfyUI) | `laden comfyui` | mehrere GB |
| Bildmodell (SDXL Lightning) | `laden bild` | 6,9 GB |
| Sprechende Figuren, freiwillig | `laden sprechen` | wird beim Laden angezeigt |

**Textmodell wählen.** Es muss gutes Deutsch schreiben, als einzelne `.gguf`-Datei auf Hugging Face liegen und mindestens 2 GB kleiner sein als der Grafikspeicher. Such ein aktuelles Modell, prüf die Lizenz und frag den Nutzer. Läuft schon ein lokaler KI-Server mit OpenAI-Schnittstelle (Atomic Chat, LM Studio), kann das Studio ihn benutzen. Dann den Port in den Einstellungen eintragen und die beiden Text-Schritte weglassen.

**ComfyUI.** Eine vorhandene Installation von Comfy Desktop wird erkannt. Erkennt PyTorch die Grafikkarte nicht, den aktuellen Befehl auf der ComfyUI-Seite nachsehen und `laden comfyui --torch-index ADRESSE` wiederholen.

**Bessere Bilder, freiwillig.** Die Beispielbilder im README sind mit FLUX.2 Klein entstanden. `laden bild` holt nur SDXL Lightning. Wer FLUX.2 Klein und Wan 2.2 in Atomic Chat installiert, muss nichts weiter einstellen: Das Studio findet beide unter `%APPDATA%\Atomic Chat\data\diffusion`.

**Lizenzen.** Jedes Modell hat eine eigene Lizenz. Beim Paket für sprechende Figuren gilt der Ton-Teil als nicht kommerziell (CC BY-NC 4.0). Wer Geld mit Videos verdient, sollte das vorher prüfen.

## 4. Starten und testen

1. `ZENTRALE.cmd` im Hauptordner doppelklicken.
2. „Erklärvideo“ wählen, Thema leer lassen, Short erstellen.
3. Das Studio nimmt ein mitgeliefertes Drehbuch. Fertig ist es, wenn unter `Desktop\Pixelstudio Exporte` eine `Final.mp4` liegt.

## Wenn etwas klemmt

- Protokolle liegen in `Programm\Protokoll` und `Programm\Bildstudio\ComfyUI.log`.
- „Zu wenig Speicher“: andere Programme schließen oder ein kleineres Textmodell wählen.
- Der Download der Text-Engine findet keine Datei: Windows-Paket von der llama.cpp-Seite laden und nach `Programm\engine-text` entpacken.
