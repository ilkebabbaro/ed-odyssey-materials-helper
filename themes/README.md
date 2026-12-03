# Temi HUD per EDOMH

Quattro temi in stile Elite Dangerous per Elite Dangerous Odyssey Materials Helper.
Sono fogli di stile JavaFX che l'app carica da sola: all'avvio legge
`~/.config/odyssey-materials-helper/style.css`, se esiste, dopo il suo tema.
Non serve modificare né ricompilare l'app.

| Tema | Font | Accento | Tab attivo | Angoli |
|---|---|---|---|---|
| `cockpit`: Cockpit HUD | Play | `#ff7100` | pieno | 0 px |
| `odyssey`: Odyssey Concourse | Titillium Web | `#ff8c2b` | barra d'accento | 4 px |
| `galmap`: Galaxy Map | Chakra Petch | `#3ccfff` | contorno | 2 px |
| `silent`: Silent Running | Rajdhani | `#e0782f` | barra d'accento | 3 px |

Tutti tolgono le ombre (`-fx-effect`), quindi il disegno dell'interfaccia costa meno.

## Usarli

Con il Flatpak (`packaging/flatpak/`) non devi fare nulla: il tema si sceglie dal
menu del tasto destro sull'icona di Materials HUD.

A mano, con l'app ufficiale installata in un altro modo:

```sh
sed "s#@FONTDIR@#file:$PWD/fonts#g" dist/cockpit.css > ~/.config/odyssey-materials-helper/style.css
```

Poi riavvia l'app. Per tornare al tema originale cancella quel `style.css`.

## Rigenerarli

`dist/` è generato da `build_themes.py`: le palette stanno in `THEMES`,
le regole di struttura in `src/structure.css.in`.

```sh
python3 -m venv .venv && .venv/bin/pip install libsass
.venv/bin/python -I build_themes.py
```

Lo script compila i SASS di questo repository, scarica JMetro 11.6.16 da Maven
Central e ne verifica lo SHA-256. Poi, per ogni tema, scrive `dist/<tema>.css`
in tre strati:

1. **Colori**: ogni dichiarazione di colore di JMetro e di EDOMH viene riemessa
   nell'ordine originale, con il colore rimappato. I grigi passano per la scala
   tonale del tema, i colori con un significato (info, positivo, negativo,
   avviso, Powerplay) per la sua palette. Così la cascata resta quella originale.
2. **Font**: ogni `-fx-font-family` diventa il font del tema.
3. **Struttura** (`src/structure.css.in`): tab, titoli, campi di testo, barre di
   scorrimento, tooltip e pop-up.

## Licenze

- I font in `fonts/` sono sotto SIL Open Font License 1.1 (c'è un `OFL.txt` in
  ogni cartella) e sono inclusi senza modifiche.
- I CSS generati contengono dichiarazioni ricolorate da JMetro (JFXtras,
  BSD-3-Clause) e dai fogli di stile di EDOMH (MIT). Entrambe le licenze
  chiedono di conservare la nota di copyright: `build_themes.py` la copia,
  uguale all'originale, in testa a ogni file.
