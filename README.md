# Sketcher

Plugin per Blender che trasforma il viewport e i render in disegni architettonici: schizzo a pennarello, disegno a matita e china, render clay a linea pulita.

> **Stato: in sviluppo (v0.2.0).** Lo stile **Render** è funzionante, in entrambe le varianti. **Sketch** e **Drawing** arrivano nelle fasi indicate nella roadmap.

## I tre stili

Si applicano in alternativa, dal pannello **Sketcher** nella sidebar del viewport (tasto `N`).

### Sketch

Disegno a mano libera con pennarello a punta grossa e fineliner, con poche linee e molta carta bianca.

- Linee di spessore molto variabile, ripassate due o tre volte, che sfuggono oltre gli angoli.
- Dettaglio minimo: le facciate restano quasi vuote, il materiale è appena accennato.
- Ombre a tratteggio rapido e parallelo, oppure campiture piatte di pennarello grigio con bordi irregolari.
- Alberi e persone ridotti a sagome o macchie.
- Bianco e nero, con al massimo un accento di colore tenue.

### Drawing

Matita e china, più curato e con più dettaglio.

- Due gerarchie di linea: contorni in china, scuri e continui; dettagli in matita, sottili e grigi.
- Linee di costruzione prospettica che prolungano gli spigoli oltre l'edificio.
- Tratteggio a matita con direzione costante e densità legata all'ombra.
- Vetri trasparenti con riflessi a strisce diagonali, doghe e fughe dei materiali resi con linee sottili.
- Carta leggermente grigia, con grana e bordi che sfumano.

### Render

Stile clay: tinte piatte e linee sottili e nette.

- Linea sottile di spessore costante, con giunzioni chiuse, su contorni e spigoli vivi.
- Due varianti: solo contorni su bianco, oppure superfici bianche o grigio chiaro con ombre morbide.
- Nessuna texture. Vegetazione *low-poly*, arbusti come volumi semplici.
- Fedele alla geometria della scena.

## Come funziona (previsto)

Il motore è unico, e ogni stile è un preset di parametri.

1. **Linee.** Freestyle per i render; nel viewport un contorno in tempo reale (Freestyle non funziona dal vivo).
2. **Campiture e ombre.** Shader e compositor che lavorano su ID oggetto, normali, profondità e ombre.
3. **Carta e finitura.** Post-processing con texture di carta, vignettatura e grana.

## Requisiti

- Blender 4.2 LTS o successivo. Provato su Blender 5.3.1 con EEVEE.

## Installazione

La versione installabile non è ancora disponibile. Per provare lo stato attuale:

1. Comprimi la cartella `sketcher/` in un file `.zip`.
2. In Blender: *Edit → Preferences → Get Extensions → Install from Disk* e scegli lo zip.
3. Attiva **Sketcher** e apri la tab *Sketcher* nella sidebar del viewport.
4. Scegli *Render*, regola i parametri e premi **Applica stile**. Il pulsante accanto ripristina le impostazioni originali della scena.
5. Premi `F12`: le linee di Freestyle compaiono solo nel render finale, non nel viewport.

## Roadmap

- [x] **Fase 0.** Struttura del repository, manifest, pannello con selettore di stile.
- [x] **Fase 1.** Stile Render: Freestyle pulito, materiale clay, sfondo piatto, spessore che diminuisce con la distanza.
- [ ] **Fase 2.** Stile Drawing: doppio set di linee, linee di costruzione, tratteggio, carta.
- [ ] **Fase 3.** Stile Sketch: linee a mano libera, campiture di pennarello, vegetazione a sagome.
- [ ] **Fase 4.** Anteprima in tempo reale nel viewport.
- [ ] **Fase 5.** Parametri per stile, preset salvabili, render di immagini e animazioni.
- [ ] **Fase 6.** Release 1.0 con zip installabile.

## Limiti noti

- L'anteprima nel viewport sarà una versione semplificata del render finale.
- Le linee di costruzione del Drawing non esistono in Freestyle e vanno calcolate a parte.

## Licenza

GPL-3.0-or-later, come richiesto per gli add-on di Blender. Il file `LICENSE` verrà aggiunto prima della prima release.
