/* Traduzione di bac.py, drinks.py, alcohol.py e ui.number: vanno cambiati insieme.
   tests/test_android.py confronta i risultati con quelli di Python.
   Gli istanti sono in millisecondi UTC; le ore locali usano il fuso del telefono. */
"use strict";

var ORA = 3600000;
var GIORNO = 24 * ORA;

function grammiAlcol(ml, frazione) {
  return ml * frazione * DATI.densita;
}

/** Numero con la virgola, arrotondato come Python: a metà esatta va alla cifra pari. */
function numero(valore, decimali) {
  if (decimali === undefined) decimali = 1;
  var testo = valore.toFixed(decimali);
  var doppio = valore * Math.pow(2, decimali + 1);
  if (Number.isInteger(doppio) && doppio % 2 !== 0) {
    var potenza = Math.pow(10, decimali);
    var sotto = Math.floor(valore * potenza);
    testo = ((sotto % 2 === 0 ? sotto : sotto + 1) / potenza).toFixed(decimali);
  }
  return testo.replace(".", ",");
}

function smaltisci(tasso, ms) {
  return Math.max(0, tasso - DATI.eliminazione * (ms / 1000) / 3600);
}

/** Tasso in g/L. `dosi`: coppie [istante, grammi]. Quelle dopo `quando` non contano. */
function stimaTasso(dosi, peso, sesso, quando) {
  if (!(peso > 0)) throw new RangeError("Il peso deve essere maggiore di zero");
  var tasso = 0;
  var ultimo = null;
  var ordinate = dosi.slice().sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
  for (var i = 0; i < ordinate.length; i++) {
    var istante = ordinate[i][0];
    var grammi = ordinate[i][1];
    if (!(grammi >= 0)) throw new RangeError("L'alcol non può essere negativo");
    if (istante > quando) break;
    if (ultimo !== null) tasso = smaltisci(tasso, istante - ultimo);
    tasso += grammi / (peso * DATI.widmark[sesso]);
    ultimo = istante;
  }
  return ultimo === null ? tasso : smaltisci(tasso, quando - ultimo);
}

function limiteLegale(categorie) {
  return categorie.length ? DATI.limiteZero : DATI.limite;
}

function haAlcol(drink) {
  return drink.grammi > 0 || drink.mancanti.length > 0;
}

/** Con il limite zero basta aver bevuto: una stima di 0 non prova che il tasso sia 0. */
function valuta(tasso, haBevuto, limite) {
  if (!haBevuto) return "no_alcohol";
  if (limite === DATI.limiteZero) return "zero_limit";
  if (tasso > limite) return "over";
  return tasso > 0 ? "under" : "estimated_zero";
}

function scarto(istante) {
  return -new Date(istante).getTimezoneOffset() * 60000;
}

/** I due istanti (fold 0 e 1) di un'ora locale: differiscono solo al cambio dell'ora. */
function istantiLocali(locale) {
  var primaScarto = scarto(locale - GIORNO);
  var dopoScarto = scarto(locale + GIORNO);
  var prima = locale - primaScarto;
  var dopo = locale - dopoScarto;
  var primaValido = scarto(prima) === primaScarto;
  var dopoValido = scarto(dopo) === dopoScarto;
  if (primaValido && !dopoValido) return [prima, prima];
  if (dopoValido && !primaValido) return [dopo, dopo];
  return [prima, dopo];
}

/** Istante dell'ora scelta più vicino a `riferimento`, mai dopo `adesso`.
    null se è nel futuro di poco, quindi quasi certamente sbagliata. */
function risolviOra(ore, minuti, riferimento, adesso) {
  var giorno = new Date(riferimento);
  var candidati = [];
  [-2, -1, 0, 1].forEach(function (g) {
    var locale = Date.UTC(giorno.getFullYear(), giorno.getMonth(), giorno.getDate() + g, ore, minuti);
    candidati = candidati.concat(istantiLocali(locale));
  });
  function piuVicino(lista) {
    return lista.reduce(function (a, b) {
      return Math.abs(b - riferimento) < Math.abs(a - riferimento) ? b : a;
    });
  }
  var vicino = piuVicino(candidati);
  if (adesso < vicino && vicino <= adesso + DATI.margineFuturoMs) return null;
  return piuVicino(candidati.filter(function (c) { return c <= adesso; }));
}

function dueCifre(n) {
  return String(n).padStart(2, "0");
}

function oraLocale(istante) {
  var d = new Date(istante);
  return dueCifre(d.getHours()) + ":" + dueCifre(d.getMinutes());
}

function etichettaGiorno(istante, adesso) {
  var d = new Date(istante);
  var oggi = new Date(adesso);
  var giorni = Math.round(
    (Date.UTC(oggi.getFullYear(), oggi.getMonth(), oggi.getDate()) -
      Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())) / GIORNO
  );
  if (giorni === 0) return "oggi";
  if (giorni === 1) return "ieri";
  return dueCifre(d.getDate()) + "/" + dueCifre(d.getMonth() + 1);
}
