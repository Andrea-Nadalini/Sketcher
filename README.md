# Sketcher

Plugin per Blender che trasforma il viewport e i render in disegni architettonici: schizzo a pennarello, disegno a matita e china, render clay a linea pulita.

> **Stato: versione 1.0.0.** I tre stili, **Sketch**, **Drawing** e **Render** (due varianti), con anteprima in tempo reale nel viewport, preset salvabili e render di immagini e animazioni. Si installa come estensione di Blender da file zip.

## I tre stili

Si applicano in alternativa, dal pannello **Sketcher** nella sidebar del viewport (tasto `N`).

### Sketch

Disegno a mano libera con pennarello a punta grossa e fineliner, con poche linee e molta carta bianca.

- Linee di spessore molto variabile, ripassate due o tre volte, che sfuggono oltre gli angoli.
- Dettaglio minimo: le facciate restano quasi vuote, il materiale è appena accennato.
- Ombre a tratteggio rapido e parallelo, oppure campiture piatte di pennarello grigio con bordi irregolari.
- Alberi e persone ridotti a sagome o macchie.
- Bianco e nero, con al massimo un accento di colore tenue.

![Esempio di stile Sketch](docs/images/example_sketch.png)

*Stile Sketch sulla scena di esempio.*

### Drawing

Matita e china, più curato e con più dettaglio.

- Due gerarchie di linea: contorni in china, scuri e continui; dettagli in matita, sottili e grigi.
- Linee di costruzione prospettica che prolungano gli spigoli oltre l'edificio.
- Tratteggio a matita diviso per superficie: solo su alcune facce in ombra, ognuna con inclinazione, densità e curvatura proprie.
- Doghe e fughe dei materiali rese con linee sottili.
- Carta leggermente grigia, con grana e bordi che sfumano.

![Esempio di stile Drawing](docs/images/example_drawing.png)

*Stile Drawing sulla scena di esempio.*

### Render

Stile clay: tinte piatte e linee sottili e nette.

- Linea sottile di spessore costante, con giunzioni chiuse, su contorni e spigoli vivi.
- Due varianti: solo contorni su bianco, oppure superfici bianche o grigio chiaro con ombre morbide.
- Nessuna texture. Vegetazione *low-poly*, arbusti come volumi semplici.
- Fedele alla geometria della scena.

![Esempio di stile Render](docs/images/example_render.png)

*Stile Render, variante Clay, sulla scena di esempio.*

## Requisiti

- Blender 5.0 o successivo. Provato su Blender 5.3.1, con EEVEE (Drawing e Sketch lo usano; il Render funziona anche con Cycles).
- Serve una camera di scena per applicare lo stile.

## Installazione

Scarica `sketcher-1.0.0.zip` dalla pagina delle [release](https://github.com/Andrea-Nadalini/Sketcher/releases).

1. In Blender: *Edit → Preferences → Get Extensions →* menu a freccia in alto a destra *→ Install from Disk*, e scegli lo zip.
2. Se compare l'avviso di accesso a Internet o ai file, è normale: l'estensione salva i tuoi preset e scrive i render dell'animazione su disco.
3. Attiva **Sketcher** (di solito si attiva da sola) e apri la tab *Sketcher* nella sidebar del viewport.
4. Scegli *Sketch*, *Drawing* o *Render*, regola i parametri e premi **Applica stile**. Il pulsante accanto ripristina le impostazioni originali della scena.
5. Il viewport mostra subito lo stile completo (meglio in vista camera, `Numpad 0`): tinte, ombre, carta, tratteggio, pennellate e linee, che seguono la vista dal vivo. Cambiando parametri si aggiorna da sola. **Ripristina** (il tasto accanto) toglie la vista dal vivo e rimette la scena com'era.
6. **Preset:** il menu sotto i pulsanti elenca i preset dello stile corrente (predefiniti e tuoi). Il `+` salva i parametri attuali con un nome, il `-` elimina un tuo preset, l'icona di aggiornamento riporta lo stile ai valori predefiniti.
7. Nel pannello **Render**: *Render immagine* renderizza il fotogramma corrente, *Render animazione* l'intervallo di fotogrammi (vedi sotto). `F12` renderizza un'immagine, ma senza ricalcolare carta e tratteggio per il fotogramma corrente.

## Note su preset e render

- **Preset:** contengono solo i parametri dello stile a cui appartengono (Sketch: quelli `sk_*` e gli spigoli; Render: variante, colori e linee; Drawing: il resto). Caricandone uno, i parametri di quello stile tornano prima ai valori predefiniti e poi si applica il preset: il risultato non dipende da ciò che c'era prima. I tuoi preset sono file JSON nella cartella di configurazione di Blender, in `sketcher_presets/<stile>/`. I predefiniti, per ora: Render (*Clay*, *Clay, linee sottili*, *Linee su bianco*), Drawing (*Predefinito*, *Matita fine*, *China decisa*, *Solo linee*), Sketch (*Predefinito*, *Marker deciso*, *Marker leggero*).
- **Render immagine:** ricalcola carta, tratteggio, pennellate e linee di costruzione per il fotogramma corrente e avvia il render.
- **Render animazione:** tratteggio, pennellate e linee di costruzione dipendono dall'inquadratura, quindi vengono ricalcolati a ogni fotogramma. Per questo l'animazione si renderizza fotogramma per fotogramma, come sequenza di immagini, con le impostazioni di *Output* (cartella e formato; i formati video sono rifiutati: si monta il video dopo). Si può interrompere con `Esc` e i fotogrammi già esistenti vengono saltati se *Sovrascrivi* è spento. Durante l'animazione l'anteprima non si riapplica da sola.
- **Stabilità:** le facce tratteggiate si scelgono in base all'identità della faccia (oggetto e orientamento) e non alla sua posizione sullo schermo, quindi restano le stesse da un fotogramma all'altro. Le pennellate dello Sketch e il tratteggio ai bordi possono invece cambiare un poco, come in un disegno a mano animato.
- **Tempi:** ogni fotogramma include due render rapidi e il calcolo di tratteggio o pennellate. Sulla scena di esempio sono circa 3 secondi in più per fotogramma, in proporzione alla complessità della scena.

## Modelli molto dettagliati

Divani, cuscini e altri modelli scansionati o importati da cataloghi hanno migliaia di facce, spesso con i vertici duplicati. Per non riempirli di linee che spezzano le superfici, Sketcher:

- unisce i vertici nella stessa posizione prima di cercare i bordi (la mesh non viene modificata);
- sui modelli a superficie liscia con più di 2000 facce disegna i contorni ma non gli spigoli nelle pieghe, e scarta i tratti interni più corti del doppio della soglia (*Solo contorni sui modelli morbidi*, acceso di default);
- scarta in ogni modello i tratti più corti di *Lunghezza minima tratti* (40 px su 1920 di larghezza; zero li lascia tutti).

## Limiti noti

- Blender 4.x non è supportato: il compositor è stato riscritto nella 5.0.
- Il vetro non è trasparente: lo stile sostituisce i materiali con uno di override.
- Alberi e persone restano i volumi della scena, senza essere ridotti a sagome.
- Le linee dal vivo del viewport sono più semplici di quelle del render finale.
- Carta, tratteggio e pennellate si vedono allineati solo in vista camera.
- L'animazione si renderizza solo come sequenza di immagini.
- Le linee di costruzione del Drawing non esistono in Freestyle e vanno calcolate a parte.

## Licenza

GPL-3.0-or-later, come richiesto per le estensioni di Blender. Il testo è nel file [LICENSE](LICENSE).
