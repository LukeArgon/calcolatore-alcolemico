// Esegue i calcoli dell'app su casi JSON letti da stdin. Lo usa tests/test_android.py.
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const assets = path.join(__dirname, "app/src/main/assets");
const ambiente = vm.createContext({ console });
for (const file of ["generati/dati.js", "generati/prodotti.js", "calcoli.js", "codici.js"]) {
  vm.runInContext(fs.readFileSync(path.join(assets, file), "utf8"), ambiente, file);
}
const casi = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify(casi.map(([funzione, ...argomenti]) => ambiente[funzione](...argomenti))));
