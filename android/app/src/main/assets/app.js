/* Schermata dell'app: i calcoli stanno in calcoli.js. Tutto resta sul telefono. */
"use strict";

(function () {
  var CHIAVE = "safenight";
  var BEVANDE = {
    birra: { nome: "Birra", ml: 330, gradi: 5 },
    vino: { nome: "Vino", ml: 125, gradi: 12 },
    superalcolico: { nome: "Superalcolico", ml: 40, gradi: 40 },
    personalizzato: { nome: "Personalizzato", ml: 200, gradi: 10 }
  };
  var ESITI = {
    no_alcohol: ["grigio", "Nessun alcol registrato."],
    zero_limit: ["rosso", "Per te il limite è zero e hai bevuto. Non guidare!"],
    over: ["rosso", "Stima sopra il limite legale. Non guidare!"],
    under: ["giallo", "Stima sotto il limite, ma il tasso reale può superarlo e i riflessi sono alterati."],
    estimated_zero: ["giallo", "Stima pari a zero, ma potresti avere ancora alcol nel sangue."]
  };
  var MAX_RISULTATI = 100;

  function $(id) { return document.getElementById(id); }

  function crea(tag, classe, testo) {
    var nodo = document.createElement(tag);
    if (classe) nodo.className = classe;
    if (testo !== undefined) nodo.textContent = testo;
    return nodo;
  }

  function mostra(nodo, testo) {
    nodo.hidden = !testo;
    if (testo) nodo.textContent = testo;
  }

  // --- MEMORIA ---
  // Android può chiudere l'app in qualsiasi momento: perdere un drink abbasserebbe la stima.
  function serataVuota() { return { drink: [], acqua: 0, bagno: 0, eventi: [] }; }

  var stato = Object.assign(serataVuota(), { peso: 70, sesso: "Maschio", categorie: [], prossimoId: 1, prodotti: {} });
  try {
    Object.assign(stato, JSON.parse(localStorage.getItem(CHIAVE)) || {});
  } catch (errore) {
    console.error("Dati salvati illeggibili", errore);
  }
  stato.categorie = stato.categorie.filter(function (c) { return DATI.categorieLimiteZero.indexOf(c) >= 0; });

  function aggiorna() {
    localStorage.setItem(CHIAVE, JSON.stringify(stato));
    disegna();
  }

  function aggiungiDrink(nome, grammi, mancanti) {
    stato.drink.push({ id: stato.prossimoId++, nome: nome, grammi: grammi, quando: Date.now(), mancanti: mancanti });
    aggiorna();
  }

  function aggiungiEvento(testo) {
    stato.eventi.push([Date.now(), testo]);
    aggiorna();
  }

  // --- RISULTATO ---
  function percento(valore) {
    return (Math.min(Math.max(valore / DATI.fondoScala, 0), 1) * 100).toFixed(1) + "%";
  }

  function disegnaRisultato() {
    var adesso = Date.now();
    var limite = limiteLegale(stato.categorie);
    var tasso = stimaTasso(stato.drink.map(function (d) { return [d.quando, d.grammi]; }), stato.peso, stato.sesso, adesso);
    var esito = ESITI[valuta(tasso, stato.drink.some(haAlcol), limite)];
    $("tasso").textContent = numero(tasso, 2);
    $("limite").textContent = limite ? numero(limite) : "0";
    $("scala").style.setProperty("--limite", percento(limite));
    $("scala").style.setProperty("--tasso", percento(tasso));
    $("dettagli").textContent = "Calcolato alle " + oraLocale(adesso) + " per " + stato.peso + " kg, " + stato.sesso.toLowerCase() + ".";
    // Si riscrive solo se cambia: altrimenti il lettore di schermo lo ripete ogni minuto
    if ($("esito").textContent !== esito[1]) {
      $("esito").className = "avviso esito " + esito[0];
      $("esito").textContent = esito[1];
    }
  }

  function disegna() {
    disegnaRisultato();
    var incompleti = stato.drink.filter(function (d) { return d.mancanti.length; }).map(function (d) { return d.nome; });
    $("incompleta").hidden = !incompleti.length;
    $("incompleti").textContent = Array.from(new Set(incompleti)).join(", ");
    $("n-drink").textContent = stato.drink.length;
    $("n-alcol").textContent = numero(stato.drink.reduce(function (somma, d) { return somma + d.grammi; }, 0));
    $("n-acqua").textContent = stato.acqua;
    $("n-bagno").textContent = stato.bagno;
    $("idratazione").hidden = stato.acqua >= stato.drink.length;
    disegnaDrink();
    disegnaCronologia();
  }

  // --- ORA DI OGNI DRINK ---
  function disegnaDrink() {
    var adesso = Date.now();
    $("sezione-drink").hidden = !stato.drink.length;
    var ordinati = stato.drink.slice().sort(function (a, b) { return a.quando - b.quando; });
    $("voci").replaceChildren.apply($("voci"), ordinati.map(function (drink) {
      var voce = crea("li");
      voce.append(crea("div", "nome", drink.nome + (drink.mancanti.length
        ? " (almeno " + numero(drink.grammi) + " g, stima incompleta)"
        : " (+" + numero(drink.grammi) + " g)")));
      var riga = crea("div", "riga");
      var ora = crea("input");
      ora.type = "time";
      ora.value = oraLocale(drink.quando);
      ora.setAttribute("aria-label", "Ora di " + drink.nome);
      ora.addEventListener("change", function () { cambiaOra(drink, ora.value); });
      var togli = crea("button", "", "Togli");
      togli.type = "button";
      togli.setAttribute("aria-label", "Togli " + drink.nome);
      togli.addEventListener("click", function () {
        mostra($("errore-ora"), "");
        stato.drink = stato.drink.filter(function (d) { return d !== drink; });
        aggiorna();
      });
      riga.append(ora, crea("span", "giorno", etichettaGiorno(drink.quando, adesso)), togli);
      voce.append(riga);
      return voce;
    }));
  }

  /** Se l'ora è nel futuro il drink tiene quella di prima. */
  function cambiaOra(drink, testo) {
    mostra($("errore-ora"), "");
    if (testo && testo !== oraLocale(drink.quando)) {
      var parti = testo.split(":").map(Number);
      var istante = risolviOra(parti[0], parti[1], drink.quando, Date.now());
      if (istante === null) {
        mostra($("errore-ora"), "Le " + testo + " non sono ancora passate: l'ora di " + drink.nome + " non è cambiata.");
      } else {
        drink.quando = istante;
      }
    }
    aggiorna();
  }

  function disegnaCronologia() {
    var voci = stato.eventi.concat(stato.drink.map(function (d) {
      return [d.quando, d.nome + " (+" + numero(d.grammi) + " g)" +
        (d.mancanti.length ? ", stima incompleta: non conteggiati " + d.mancanti.join(", ") : "")];
    })).sort(function (a, b) { return b[0] - a[0]; });
    $("cronologia-vuota").hidden = voci.length > 0;
    $("cronologia").replaceChildren.apply($("cronologia"), voci.map(function (voce) {
      var riga = crea("li");
      riga.append(crea("b", "", oraLocale(voce[0])), " " + voce[1]);
      return riga;
    }));
  }

  // --- CAMPI NUMERICI ---
  /** Campo con − e +. `leggi()` restituisce null se il valore non è valido: non lo corregge mai da solo. */
  function campoNumerico(id, min, max, passo, decimali, alCambio) {
    var campo = $(id);
    function leggi() {
      var testo = campo.value.trim().replace(",", ".");
      var modello = decimali ? /^\d+(\.\d+)?$/ : /^\d+$/;
      var valore = modello.test(testo) ? Number(testo) : null;
      return valore !== null && valore >= min && valore <= max ? valore : null;
    }
    function scrivi(valore) {
      campo.value = String(valore).replace(".", ",");
      if (decimali && Number.isInteger(valore)) campo.value += ",0";
      controlla();
    }
    function controlla() {
      var valore = leggi();
      campo.setAttribute("aria-invalid", valore === null);
      alCambio(valore);
    }
    campo.addEventListener("input", controlla);
    var bottoni = $("passi-" + id).querySelectorAll("button");
    [-passo, passo].forEach(function (delta, i) {
      bottoni[i].addEventListener("click", function () {
        var valore = leggi();
        if (valore === null) return;
        scrivi(Math.round(Math.min(max, Math.max(min, valore + delta)) * 100) / 100);
      });
    });
    function svuota() {
      campo.value = "";
      controlla();
    }
    return { leggi: leggi, scrivi: scrivi, svuota: svuota };
  }

  function controllaBevanda() {
    var errore = "";
    if (ml.leggi() === null) errore = "La quantità deve essere un numero intero tra 1 e 2000 ml.";
    else if (gradi.leggi() === null) errore = "La gradazione deve essere tra 0,1 e 100% vol.";
    mostra($("errore-bevanda"), errore);
    $("aggiungi-bevanda").disabled = Boolean(errore);
  }

  var ml = campoNumerico("ml", 1, 2000, 5, false, controllaBevanda);
  var gradi = campoNumerico("gradi", 0.1, 100, 0.5, true, controllaBevanda);

  var peso = campoNumerico("peso", 40, 150, 1, false, function (valore) {
    mostra($("errore-peso"), valore === null
      ? "Il peso deve essere un numero intero tra 40 e 150 kg. Il calcolo usa ancora " + stato.peso + " kg." : "");
    if (valore !== null && valore !== stato.peso) {
      stato.peso = valore;
      aggiorna();
    }
  });

  // --- BEVANDA ---
  function tipoScelto() { return document.querySelector("input[name=tipo]:checked").value; }

  function scegliTipo() {
    var tipo = tipoScelto();
    $("campo-nome").hidden = tipo !== "personalizzato";
    $("nome").value = "";
    ml.scrivi(BEVANDE[tipo].ml);
    gradi.scrivi(BEVANDE[tipo].gradi);
  }

  document.querySelectorAll("input[name=tipo]").forEach(function (radio) {
    radio.addEventListener("change", scegliTipo);
  });

  $("aggiungi-bevanda").addEventListener("click", function () {
    var quantita = ml.leggi();
    var gradazione = gradi.leggi();
    if (quantita === null || gradazione === null) return;
    var nome = $("nome").value.trim() || BEVANDE[tipoScelto()].nome;
    aggiungiDrink(nome + " " + quantita + " ml, " + numero(gradazione) + "%", grammiAlcol(quantita, gradazione / 100), []);
  });

  // --- CODICE A BARRE ---
  // Il drink si aggiunge solo dopo la conferma: i valori mancanti restano vuoti e vanno scritti.
  var codiceCercato = null;

  function controllaProdotto() {
    var errore = "";
    if (prodottoMl.leggi() === null) errore = "Scrivi quanti ml ne bevi, da 1 a 2000.";
    else if (prodottoGradi.leggi() === null) errore = "Scrivi la gradazione indicata sull'etichetta, da 0,1 a 100% vol. Se è 0,0% non serve aggiungerla.";
    mostra($("errore-prodotto"), errore);
    $("aggiungi-prodotto").disabled = Boolean(errore);
  }

  var prodottoMl = campoNumerico("prodotto-ml", 1, 2000, 5, false, controllaProdotto);
  var prodottoGradi = campoNumerico("prodotto-gradi", 0.1, 100, 0.5, true, controllaProdotto);

  function compila(campo, valore) {
    if (valore === null) campo.svuota();
    else campo.scrivi(valore);
  }

  function esitoProdotto(colore, testo) {
    $("prodotto-esito").className = "avviso " + colore;
    $("prodotto-esito").textContent = testo;
  }

  function mostraProdotto(testo) {
    codiceCercato = normalizzaCodice(testo);
    var salvato = codiceCercato && Object.prototype.hasOwnProperty.call(stato.prodotti, codiceCercato) ? stato.prodotti[codiceCercato] : null;
    var trovato = codiceCercato && !salvato ? cercaProdotto(codiceCercato) : null;
    var dati = salvato || trovato || { nome: "", ml: null, gradi: null };
    // Di vino e superalcolici non si beve la bottiglia intera
    var bottiglia = trovato && !trovato.birra && trovato.ml > 500 ? trovato.ml : null;
    $("codice").value = codiceCercato || testo;
    $("prodotto-nome").value = dati.nome;
    compila(prodottoMl, bottiglia ? null : dati.ml);
    compila(prodottoGradi, dati.gradi);
    if (salvato) {
      esitoProdotto("grigio", "Sono i dati che hai confermato l'ultima volta. Correggi la quantità se è diversa.");
    } else if (trovato) {
      var mancano = [];
      if (bottiglia) mancano.push("quanto ne bevi (la bottiglia è da " + bottiglia + " ml)");
      else if (dati.ml === null) mancano.push("la quantità");
      if (dati.gradi === null) mancano.push("la gradazione");
      esitoProdotto("giallo", mancano.length
        ? "Prodotto trovato, ma devi scrivere tu " + mancano.join(" e ") + ". Controlla il resto sull'etichetta."
        : "Prodotto trovato. Confronta quantità e gradazione con l'etichetta prima di confermare.");
    } else {
      esitoProdotto("giallo", codiceCercato
        ? "Prodotto non trovato. Scrivi i dati dell'etichetta: la prossima volta l'app lo riconosce."
        : "Codice non valido: controlla le cifre, oppure scrivi i dati dell'etichetta.");
    }
  }

  function apriProdotto() {
    if (!$("prodotto").open) $("prodotto").showModal();
    $("prodotto").scrollTop = 0;
  }

  /** Chiamata da MainActivity dopo la scansione. */
  window.codiceLetto = function (testo) {
    mostraProdotto(testo);
    apriProdotto();
  };

  /** Chiamata da MainActivity se la fotocamera non si può usare. */
  window.senzaFotocamera = function () {
    mostraProdotto("");
    esitoProdotto("giallo", "Non posso usare la fotocamera: consentila nelle impostazioni del telefono. Intanto puoi scrivere il codice, oppure i dati dell'etichetta.");
    apriProdotto();
  };

  $("scansiona").addEventListener("click", function () {
    if (window.Telefono) window.Telefono.scansiona();
    else window.senzaFotocamera();
  });
  $("cerca-codice").addEventListener("submit", function (evento) {
    evento.preventDefault();
    $("codice").blur();
    mostraProdotto($("codice").value.trim());
  });
  $("prodotto-chiudi").addEventListener("click", function () { $("prodotto").close(); });
  $("aggiungi-prodotto").addEventListener("click", function () {
    var quantita = prodottoMl.leggi();
    var gradazione = prodottoGradi.leggi();
    if (quantita === null || gradazione === null) return;
    var nome = $("prodotto-nome").value.trim() || "Drink";
    if (codiceCercato) stato.prodotti[codiceCercato] = { nome: nome, ml: quantita, gradi: gradazione };
    aggiungiDrink(nome + " " + quantita + " ml, " + numero(gradazione) + "%", grammiAlcol(quantita, gradazione / 100), []);
    $("prodotto").close();
  });

  // --- SCHEDE ---
  var schede = Array.from(document.querySelectorAll("[role=tab]"));
  schede.forEach(function (scheda) {
    scheda.addEventListener("click", function () {
      schede.forEach(function (altra) {
        altra.setAttribute("aria-selected", altra === scheda);
        $(altra.getAttribute("aria-controls")).hidden = altra !== scheda;
      });
    });
  });

  // --- RICERCA DI COCKTAIL E CIBI ---
  function semplifica(testo) {
    return testo.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  var ricerca = null; // { nomi, testi, scegli }

  function apriRicerca(titolo, nomi, testi, scegli) {
    ricerca = { nomi: nomi, testi: testi, scegli: scegli };
    $("ricerca-titolo").textContent = titolo;
    $("ricerca-testo").value = "";
    filtra();
    $("ricerca").showModal();
    $("ricerca").scrollTop = 0;
    $("ricerca-testo").focus();
  }

  function filtra() {
    var parole = semplifica($("ricerca-testo").value).split(/\s+/).filter(Boolean);
    var trovati = [];
    ricerca.testi.forEach(function (testo, i) {
      if (parole.every(function (p) { return testo.indexOf(p) >= 0; })) trovati.push(i);
    });
    $("ricerca-elenco").replaceChildren.apply($("ricerca-elenco"), trovati.slice(0, MAX_RISULTATI).map(function (i) {
      var voce = crea("li");
      var bottone = crea("button", "", ricerca.nomi[i]);
      bottone.type = "button";
      bottone.addEventListener("click", function () {
        ricerca.scegli(i);
        $("ricerca").close();
      });
      voce.append(bottone);
      return voce;
    }));
    $("ricerca-nota").textContent = !trovati.length ? "Nessun risultato."
      : trovati.length > MAX_RISULTATI ? "Primi " + MAX_RISULTATI + " di " + trovati.length + ". Scrivi per restringere la ricerca." : "";
  }

  $("ricerca-testo").addEventListener("input", filtra);
  $("ricerca-chiudi").addEventListener("click", function () { $("ricerca").close(); });

  /** `voci` sono coppie [nome italiano, nome inglese]: si mostra il primo, si cerca in entrambi. */
  function tendina(id, vuoto, titolo, voci, alCambio) {
    var nomi = voci.map(function (v) { return v[0]; });
    var testi = voci.map(function (v) { return semplifica(v[0] + " " + v[1]); });
    var bottone = $(id);
    var freccia = '<svg aria-hidden="true"><use href="#i-giu"/></svg>';
    function imposta(indice) {
      bottone.classList.toggle("vuota", indice === null);
      bottone.replaceChildren(crea("span", "", indice === null ? vuoto : nomi[indice]));
      bottone.insertAdjacentHTML("beforeend", freccia);
      alCambio(indice);
    }
    bottone.addEventListener("click", function () { apriRicerca(titolo, nomi, testi, imposta); });
    imposta(null);
  }

  var cocktailScelto = null;
  tendina("scegli-cocktail", "Cerca un cocktail", "Cerca un cocktail", DATI.cocktail.map(function (c) { return [c[0], c[3]]; }), function (i) {
    cocktailScelto = i === null ? null : DATI.cocktail[i];
    $("aggiungi-cocktail").disabled = !cocktailScelto;
    mostra($("avviso-cocktail"), cocktailScelto && cocktailScelto[2].length
      ? "Stima incompleta per " + cocktailScelto[0] + ". Manca la quantità in ml di " + cocktailScelto[2].join(", ") +
        ". L'alcol reale è superiore ai " + numero(cocktailScelto[1]) + " g calcolati."
      : "");
  });
  $("aggiungi-cocktail").addEventListener("click", function () {
    aggiungiDrink(cocktailScelto[0], cocktailScelto[1], cocktailScelto[2]);
  });

  var ciboScelto = null;
  tendina("scegli-cibo", "Cerca un cibo", "Cerca un cibo", DATI.cibi, function (i) {
    ciboScelto = i === null ? null : DATI.cibi[i][0];
    $("aggiungi-cibo").disabled = !ciboScelto;
  });
  $("aggiungi-cibo").addEventListener("click", function () { aggiungiEvento("Cibo: " + ciboScelto); });

  // --- ACQUA, BAGNO, PROFILO, RESET ---
  $("acqua").addEventListener("click", function () {
    stato.acqua++;
    aggiungiEvento("Idratazione: +1 bicchiere acqua");
  });
  $("bagno").addEventListener("click", function () {
    stato.bagno++;
    aggiungiEvento("Evento: Minzione");
  });

  $("sesso").value = stato.sesso;
  $("sesso").addEventListener("change", function () {
    stato.sesso = $("sesso").value;
    aggiorna();
  });

  DATI.categorieLimiteZero.forEach(function (categoria) {
    var riga = crea("label");
    var casella = crea("input");
    casella.type = "checkbox";
    casella.checked = stato.categorie.indexOf(categoria) >= 0;
    casella.addEventListener("change", function () {
      stato.categorie = stato.categorie.filter(function (c) { return c !== categoria; });
      if (casella.checked) stato.categorie.push(categoria);
      aggiorna();
    });
    riga.append(casella, categoria);
    $("categorie").append(riga);
  });

  $("azzera").addEventListener("click", function () {
    mostra($("errore-ora"), "");
    Object.assign(stato, serataVuota());
    aggiorna();
  });

  [0, 0.5, 1, 1.5, 2].forEach(function (t) {
    var tacca = crea("span", "", t % 1 ? numero(t) : String(t));
    tacca.style.left = percento(t);
    $("tacche").append(tacca);
  });

  /** Tasto Indietro di Android: true se ha chiuso qualcosa, false se si può uscire. */
  window.indietro = function () {
    var aperto = document.querySelector("dialog[open]");
    if (!aperto) return false;
    aperto.close();
    return true;
  };

  scegliTipo();
  peso.scrivi(stato.peso);
  disegna();
  // Il tasso cambia col tempo: ogni minuto e quando si riapre l'app
  setInterval(disegnaRisultato, 60000);
  document.addEventListener("visibilitychange", function () { if (!document.hidden) disegna(); });
})();
