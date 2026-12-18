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

## Scena di esempio

Le immagini qui sopra vengono da [examples/example_scene.py](examples/example_scene.py), che costruisce sempre la stessa scena (volume a sbalzo con frangisole, basamento vetrato, garage, vegetazione low-poly), applica uno stile e salva il render. In una sessione Blender aperta:

```python
exec(open(r"<percorso>/examples/example_scene.py").read())
REPO = r"<percorso del repository>"
build_scene()
render_style("DRAWING", REPO + r"/docs/images/example_drawing.png")
remove_scene()
```

## Come funziona (previsto)

Il motore è unico, e ogni stile è un preset di parametri.

1. **Linee.** Freestyle per i render; nel viewport un'anteprima in tempo reale, con le linee disegnate dalla GPU (Freestyle non funziona dal vivo).
2. **Campiture e ombre.** Shader e compositor che lavorano su ID oggetto, normali, profondità e ombre.
3. **Carta e finitura.** Post-processing con texture di carta, vignettatura e grana.

## Requisiti

- Blender 5.0 o successivo. Provato su Blender 5.3.1, con EEVEE (Drawing e Sketch lo usano; il Render funziona anche con Cycles).
- Serve una camera di scena per applicare lo stile.

## Installazione

Scarica `sketcher-1.0.0.zip` dalla pagina delle [release](https://github.com/Andrea-Nadalini/Sketcher/releases), oppure costruiscilo dal repository (vedi sotto).

1. In Blender: *Edit → Preferences → Get Extensions →* menu a freccia in alto a destra *→ Install from Disk*, e scegli lo zip.
2. Se compare l'avviso di accesso a Internet o ai file, è normale: l'estensione salva i tuoi preset e scrive i render dell'animazione su disco.
3. Attiva **Sketcher** (di solito si attiva da sola) e apri la tab *Sketcher* nella sidebar del viewport.
4. Scegli *Sketch*, *Drawing* o *Render*, regola i parametri e premi **Applica stile**. Il pulsante accanto ripristina le impostazioni originali della scena.
5. Il viewport mostra subito lo stile completo (meglio in vista camera, `Numpad 0`): tinte, ombre, carta, tratteggio, pennellate e linee, che seguono la vista dal vivo. Cambiando parametri si aggiorna da sola. **Ripristina** (il tasto accanto) toglie la vista dal vivo e rimette la scena com'era.
6. **Preset:** il menu sotto i pulsanti elenca i preset dello stile corrente (predefiniti e tuoi). Il `+` salva i parametri attuali con un nome, il `-` elimina un tuo preset, l'icona di aggiornamento riporta lo stile ai valori predefiniti.
7. Nel pannello **Render**: *Render immagine* renderizza il fotogramma corrente, *Render animazione* l'intervallo di fotogrammi (vedi sotto). `F12` renderizza un'immagine, ma senza ricalcolare carta e tratteggio per il fotogramma corrente.

## Roadmap

- [x] **Fase 0.** Struttura del repository, manifest, pannello con selettore di stile.
- [x] **Fase 1.** Stile Render: Freestyle pulito, materiale clay, sfondo piatto, spessore che diminuisce con la distanza.
- [x] **Fase 2.** Stile Drawing: china e matita, linee di costruzione diradate, incurvatura e raddoppio delle linee, tratteggio per superficie, carta con grana.
- [x] **Fase 3.** Stile Sketch: pennarello a punta piatta con spessore variabile, overshoot e ripasso del contorno, campitura minima a pennellate di pennarello ad alcol sulle sole ombre profonde, render di esempio nel README.
- [x] **Fase 4.** Anteprima in tempo reale nel viewport: stile completo in vista camera, linee disegnate dalla GPU con occlusione, riapplicazione automatica dopo le modifiche.
- [x] **Fase 5.** Parametri per stile, preset salvabili (con tre predefiniti per stile), render di immagini e animazioni con ricalcolo per fotogramma.
- [x] **Fase 6.** Release 1.0: file `LICENSE`, manifest validato, zip installabile provato in un Blender isolato.

## Note sullo stile Sketch

- **Linee:** pennarello a punta piatta, con lo spessore che cambia a seconda dell'inclinazione e lungo il tratto. Le linee superano gli angoli dei volumi (`Overshoot`), hanno tremolio e incurvatura, e il contorno esterno dei volumi è ripassato una seconda volta, spostato (`Ripasso`) e più spesso (`Contorno marcato`). I tratti più corti della `Soglia dettagli` vengono eliminati, per lasciare poche linee.
- **Ombre:** niente tratteggio. Solo le ombre più profonde (sotto lo sbalzo, nelle zone arretrate, le ombre portate) ricevono poche pennellate larghe di pennarello ad alcol, strette e quasi verticali. Ogni pennellata supera un po' il bordo dell'ombra, le direzioni variano di qualche grado e solo dove due pennellate si sovrappongono il grigio è più scuro. La forma delle ombre si ricava con un render rapido a bassa risoluzione all'applicazione dello stile. `Soglia ombra` regola quanto è profonda un'ombra per riceverle: dipende dall'illuminazione della scena.
- **Limite:** i dettagli ripetuti (doghe, montanti) restano linee singole, non vengono semplificati a gruppi. Con molti elementi ravvicinati il disegno si infittisce.
- **Alberi e persone:** non vengono ridotti a sagome o macchie: restano i volumi della scena, con il solo contorno.

## Note sullo stile Drawing

- **Motore:** usa EEVEE (le ombre si leggono con il nodo Shader to RGB e con due render rapidi a bassa risoluzione). Se la scena usa un altro motore, Sketcher passa a EEVEE e il ripristino rimette quello originale.
- **Linee:** una via di mezzo tra la geometria netta del Render e la mano libera. La china traccia una volta contorni e spigoli, con una lieve incurvatura che cambia da linea a linea (`Incurvatura`). Le linee più vicine alla camera sono ripassate una seconda volta, più sottili e leggermente spostate, e il ripasso sfuma fino a sparire con la distanza (`Raddoppia le vicine`). La matita, più sottile e grigia, disegna solo i dettagli (bordi tra materiali e spigoli marcati).
- **Linee di costruzione:** prolungamenti degli spigoli lunghi e visibili. Non si usa Freestyle: gli spigoli vivi delle mesh vengono proiettati, si tengono quelli visibili dalla camera (raycast), quelli allineati si fondono, e per ogni zona restano al massimo una o due estremità, scelte tra le linee più lunghe. Dove si addensano ne rimangono poche, quindi niente raggiere. Si regolano con `Densità`, `Lunghezza minima` e `Prolungamento`, e si limitano a una collezione con `Solo collezione`. Sono disegnate sulla carta, quindi dipendono dalla camera al momento di *Applica*.
- **Mano libera in più:** tremolio, overshoot e tratto doppio della matita restano parametri, spenti di default. 
- **Tratteggio:** diviso per superficie. Ogni faccia di ogni volume è un campo a sé e solo una parte dei campi in ombra viene tratteggiata (`Superfici tratteggiate`, metà per default, quindi molto meno del 50% delle superfici totali). Ogni campo ha inclinazione (`Variazione angolo`), densità e incurvatura (`Curvatura`) proprie, e tratti con pressione ed estremi irregolari, così non si legge come un'unica retinatura. Il tratteggio incrociato compare solo nelle parti più scure dei campi già tratteggiati. `Seme` cambia la scelta dei campi. Le superfici curve e levigate si spezzano in facce piccole, che sotto una soglia di area restano senza tratteggio. È calcolato in coordinate di schermo e ricalcolato a ogni fotogramma di un'animazione.
- **Carta:** immagine con grana e bordi chiari, generata alla risoluzione del render e moltiplicata nel compositor.
- **Vetro e materiali:** il materiale di override rende opaco ogni oggetto, quindi i vetri non sono trasparenti.

## Note su preset e render

- **Preset:** contengono solo i parametri dello stile a cui appartengono (Sketch: quelli `sk_*` e gli spigoli; Render: variante, colori e linee; Drawing: il resto). Caricandone uno, i parametri di quello stile tornano prima ai valori predefiniti e poi si applica il preset: il risultato non dipende da ciò che c'era prima. I tuoi preset sono file JSON nella cartella di configurazione di Blender, in `sketcher_presets/<stile>/`. I predefiniti, per ora: Render (*Clay*, *Clay, linee sottili*, *Linee su bianco*), Drawing (*Predefinito*, *Matita fine*, *China decisa*, *Solo linee*), Sketch (*Predefinito*, *Marker deciso*, *Marker leggero*).
- **Render immagine:** ricalcola carta, tratteggio, pennellate e linee di costruzione per il fotogramma corrente e avvia il render.
- **Render animazione:** tratteggio, pennellate e linee di costruzione dipendono dall'inquadratura, quindi vengono ricalcolati a ogni fotogramma. Per questo l'animazione si renderizza fotogramma per fotogramma, come sequenza di immagini, con le impostazioni di *Output* (cartella e formato; i formati video sono rifiutati: si monta il video dopo). Si può interrompere con `Esc` e i fotogrammi già esistenti vengono saltati se *Sovrascrivi* è spento. Durante l'animazione l'anteprima non si riapplica da sola.
- **Stabilità:** le facce tratteggiate si scelgono in base all'identità della faccia (oggetto e orientamento) e non alla sua posizione sullo schermo, quindi restano le stesse da un fotogramma all'altro. Le pennellate dello Sketch e il tratteggio ai bordi possono invece cambiare un poco, come in un disegno a mano animato.
- **Tempi:** ogni fotogramma include due render rapidi e il calcolo di tratteggio o pennellate. Sulla scena di esempio sono circa 3 secondi in più per fotogramma, in proporzione alla complessità della scena.

## Note sull'anteprima viewport

- **Cosa mostra:** tutto lo stile, come il render. *Applica stile* applica lo stile per intero (materiale, mondo, carta, tratteggio, pennellate, linee di costruzione) e portano il viewport in modalità Rendered con il compositor attivo. Sopra, le linee sono disegnate dalla GPU: spigoli vivi, bordi e contorni ricavati in Python dalle mesh, con gli stessi colori e spessori dello stile, perché Freestyle non lavora dal vivo.
- **Differenze dal render:** nel viewport le linee sono più semplici (niente ripasso e niente sfumatura con la distanza). Nello Sketch sporgono e hanno un lieve cedimento, nel Drawing una sporgenza minima. Il render finale (`F12`) usa Freestyle.
- **Vista camera:** carta, tratteggio, pennellate e linee di costruzione sono calcolati per la camera di scena, quindi si vedono allineati solo in vista camera (`Numpad 0`). In altre viste restano tinte, ombre e linee.
- **Aggiornamento:** le linee seguono la vista in tempo reale. Se cambi parametri, camera o geometria, lo stile viene riapplicato da solo dopo circa un secondo di quiete: tratteggio e pennellate richiedono qualche secondo di calcolo. Serve una camera di scena.
- **Occlusione:** le linee dietro le facce non si vedono. Sketcher scrive da sé la profondità delle mesh prima di disegnare le linee, perché il depth buffer del viewport non è affidabile con tutti i motori.
- **Spegnere:** *Ripristina* toglie le linee dal vivo, rimette shading, overlay e compositor del viewport com'erano e riporta la scena allo stato originale.
- **Scene pesanti:** gli spigoli si ricalcolano solo quando cambia la geometria. Sopra circa 2,5 milioni di spigoli le linee dal vivo non vengono più disegnate.

## Costruire lo zip

Dal repository, con l'eseguibile di Blender (il percorso cambia da sistema a sistema):

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --factory-startup --background --command extension build --source-dir sketcher --output-dir dist
```

Prima, `extension validate sketcher` controlla il manifest.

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
