# Materials HUD: Flatpak locale per Bazaar

Un Flatpak, costruito sul tuo computer, che avvia la **release ufficiale** di
Elite Dangerous Odyssey Materials Helper con i temi HUD di `themes/`.
Si installa e si aggiorna da Bazaar, come un'app di Flathub.

## Perché un wrapper e non una build dai sorgenti

Dalla 3.15 una parte di EDOMH (`nl.edomh.core`, `nl.edomh.ui`) è closed source
e sta su un repository Maven privato: l'autore conferma che non si può
compilare in proprio (issue #1030). Quindi:

- `build.sh` scarica lo zip ufficiale `portable` da GitHub e ne verifica lo
  SHA-256 pubblicato. I file finiscono nel Flatpak **senza modifiche**.
- I temi passano per il `style.css` personalizzato, una funzione prevista
  dall'app stessa.
- L'EULA di EDOMH vieta di ridistribuire i binari: il repository Flatpak
  creato da `build.sh` resta in `~/.local/share/materials-hud/repo` e **non va
  pubblicato**. Questo vale anche per i file `.flatpakref` e `.flatpakrepo`.
- Il nome è diverso da EDOMH perché `TRADEMARKS.MD` non permette di usare il
  marchio per versioni modificate. Anche l'icona è originale.

## Installare

Requisiti: `flatpak`, il runtime `org.freedesktop.Platform//26.08` (su Bazzite
c'è già), `curl`, `unzip`, `gpg`, ImageMagick (`magick`). Su Bazzite ci sono già tutti.

```sh
packaging/flatpak/build.sh --install
```

Lo script:

1. scarica e verifica EDOMH 3.15.13 (180 MB, una volta sola);
2. cerca le cartelle dei journal di Elite Dangerous nei prefissi di Heroic,
   Lutris e Steam, e dà all'app l'accesso in sola lettura a quelle che trova.
   Una cartella diversa si passa con `--journal DIR`;
3. assembla il Flatpak e lo esporta in un repository locale firmato con una
   chiave GPG creata apposta (`~/.local/share/materials-hud/gnupg`);
4. con `--install` aggiunge il remote `materials-hud-local` all'installazione
   utente, e installa o aggiorna l'app.

Da lì Materials HUD compare in Bazaar (cerca "Materials HUD"), che lo mostra
anche tra gli aggiornamenti quando rilanci `build.sh`. Senza `--install`, apri
`~/.local/share/materials-hud/materials-hud.flatpakref` con Bazaar.

Al primo avvio EDOMH mostra l'EULA e alcune domande (EDDN, schema URL). Allo
schema URL puoi rispondere di no: lo registra già il Flatpak.

## Cambiare tema

Tasto destro sull'icona di Materials HUD: Cockpit HUD, Odyssey Concourse,
Galaxy Map, Silent Running o Tema originale. La scelta resta per gli avvii
successivi. Il tema si applica all'avvio: se l'app è già aperta, chiudila e
riaprila. Da terminale:

```sh
flatpak run io.github.ilkebabbaro.MaterialsHud --theme=galmap
```

Un tuo `style.css` scritto a mano (senza la riga `managed-by: edomh-hud-themes`)
non viene mai toccato.

## Alleggerimento

Il launcher (`materials-hud.sh`) avvia la JVM ufficiale con:

- `-XX:+UseCompactObjectHeaders`: intestazioni degli oggetti da 12 a 8 byte, quindi heap più piccolo;
- `-XX:+UseStringDeduplication`: il GC unisce le stringhe duplicate, che sono tante nei journal;
- una **cache AOT** (JDK 25): la prima sessione che dura almeno un minuto
  registra le classi usate, e alla chiusura scrive la cache in
  `~/.var/app/io.github.ilkebabbaro.MaterialsHud/cache/materials-hud/`
  (circa 120 MB su disco). Dagli avvii successivi l'app parte più in fretta.

Alla prima chiusura l'app impiega qualche secondo in più a terminare, perché
scrive la cache.

Si usa la release `portable`, che non avvia la seconda JVM dell'auto-updater.

Misure nel sandbox di test (offline, 2 CPU, stessi journal, tema originale,
3 avvii per riga; l'RSS oscilla di circa ±50 MiB tra un avvio e l'altro):

| JVM | Interfaccia pronta | RSS dopo 45 s |
|---|---|---|
| come il launcher ufficiale | 11,0 s | 884 MiB |
| + header compatti e deduplicazione | 10,1 s | 898 MiB |
| + cache AOT | **8,1 s** (−26%) | **778 MiB** (−12%) |

Sull'RSS i due flag spariscono nel rumore, ma il log del GC mostra l'effetto:
dopo il GC periodico l'heap occupato scende da 415 a 382 MB (−8%).
Un tema HUD aggiunge circa 0,3 s all'avvio, il tempo di leggere 480 KB di CSS.
Per avviare la JVM esattamente come il launcher ufficiale:

```sh
flatpak override --user --env=MATERIALS_HUD_LIGHT=0 io.github.ilkebabbaro.MaterialsHud
```

## Permessi

Rete (EDDN, aggiornamenti e servizi di EDOMH), X11 (JavaFX disegna con GTK3
su X11, anche sotto Wayland tramite XWayland), GPU, audio per le notifiche, la
cartella Download per le esportazioni e i journal in sola lettura. I dati di EDOMH stanno in
`~/.var/app/io.github.ilkebabbaro.MaterialsHud/`.

## Aggiornare EDOMH

In `build.sh` cambia `EDOMH_VERSION` e `EDOMH_SHA256`. Il nuovo hash lo dà GitHub:

```sh
gh api repos/jixxed/ed-odyssey-materials-helper/releases/tags/<versione> \
  --jq '.assets[] | select(.name|endswith("portable.linux.zip")) | .digest'
```

Poi rilancia `build.sh --install`, oppure aggiorna da Bazaar.

## Disinstallare

```sh
flatpak uninstall --user --delete-data io.github.ilkebabbaro.MaterialsHud
flatpak remote-delete --user materials-hud-local
rm -rf ~/.local/share/materials-hud ~/.cache/materials-hud-build
```
