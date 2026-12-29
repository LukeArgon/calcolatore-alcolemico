/* Riconosce i prodotti dal codice a barre, senza internet.
   PRODOTTI ha una riga per prodotto: codice, nome, ml della confezione, % vol, "b" se è birra.
   I valori che mancano restano null: vanno chiesti, mai supposti. */
"use strict";

/** Codice a 8 o 13 cifre, come in prodotti.tsv, o null se la cifra di controllo è sbagliata. */
function normalizzaCodice(testo) {
  var cifre = testo.replace(/\s/g, "").replace(/^0+/, "");
  if (!/^\d{6,13}$/.test(cifre)) return null;
  cifre = cifre.padStart(cifre.length <= 8 ? 8 : 13, "0");
  var somma = 0;
  for (var i = 0; i < cifre.length; i++) {
    somma += Number(cifre[cifre.length - 1 - i]) * (i % 2 ? 3 : 1);
  }
  return somma % 10 ? null : cifre;
}

/** Prodotto con quel codice già normalizzato, o null se non è nell'elenco. */
function cercaProdotto(codice) {
  var inizio = PRODOTTI.indexOf("\n" + codice + "\t");
  if (inizio < 0) return null;
  var campi = PRODOTTI.slice(inizio + 1, PRODOTTI.indexOf("\n", inizio + 1)).split("\t");
  return {
    nome: campi[1],
    ml: campi[2] ? Number(campi[2]) : null,
    gradi: campi[3] ? Number(campi[3]) : null,
    birra: campi[4] === "b"
  };
}
