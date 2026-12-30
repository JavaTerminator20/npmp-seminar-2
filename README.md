# Prevajalnik iz logičnih izrazov v gensko regulatorna omrežja

Koda in poročilo za 2. seminarsko nalogo pri predmetu NPMP (skupina 10).
Prevajalnik logični izraz pretvori v vrata NOR, izpiše model v jeziku
Antimony in ga simulira v okolju Tellurium.

## Zgradba

| Pot | Vsebina |
|---|---|
| `koda/prevajalnik.py` | razčlenjevalnik, pretvorba v NOR, izpis modela Antimony |
| `koda/simulate.py` | simulacija vezja in pravilnostna tabela |
| `koda/poskusi.py` | vsi poskusi iz poročila, rezultati gredo v `koda/results/` |
| `koda/test_razcleni.py` | testi razčlenjevalnika |
| `Skupina10/` | poročilo: `main.tex` (poglavje), `seminar.tex` (ovojnica), `img/` (slike) |
| `kaj_ni_delovalo.md` | zapiski o neuspelih poskusih |

## Namestitev

Potrebujemo [uv](https://docs.astral.sh/uv/) in Python 3.12 ali novejši.
Rezultati v poročilu so nastali s Pythonom 3.12 in Telluriumom 2.2.13.1.

```
cd koda
uv sync
```

## Ponovitev rezultatov iz poročila

```
cd koda
uv run poskusi.py
```

Zagon traja okoli 5 s. Pred začetkom izbriše mapo `results/` in jo
ustvari na novo. Simulacije so deterministične, zato so rezultati
vsakič enaki.

| Poskus | Kaj naredi | Izhod v `results/` |
|---|---|---|
| 1 | pravilnost, šumna rezerva in cena prevoda | `tabele/p1_*.csv`, `modeli/*.ant` |
| 2 | časovni potek vezja XOR | `slike/p2_*.pdf`, `tabele/p2_*.csv` |
| 3 | vpliv Hillovega koeficienta n | `slike/p3_*.pdf`, `tabele/p3_*.csv` |
| 4 | obnova signala v verigi vrat NOT | `slike/p4_*.pdf`, `tabele/p4_*.csv` |
| 5 | graf vezja XOR | `slike/p5_*.pdf` |

Samo izbrane poskuse poženemo z `uv run poskusi.py 3 4`.
Seznam poskusov izpiše `uv run poskusi.py --seznam`.
Uporabljeni parametri in različice orodij so v `results/parametri.json`.

Slike v `Skupina10/img/` so kopije PDF-jev iz `koda/results/slike/`.

## Preizkus enega izraza

```
cd koda
uv run python -c "from simulate import preveri; preveri('(a & !b) | (!a & b)')"
```

Izpiše pravilnostno tabelo z izhodi v nM. Podprti so `!` ali `~`,
`&` ali `&&`, `|` ali `||` in oklepaji.

## Testi razčlenjevalnika

```
cd koda
uv run python test_razcleni.py
```

## Prevod poročila

```
cd Skupina10
latexmk seminar
```

Rezultat je `Skupina10/seminar.pdf`, vmesne datoteke so v `build/`.
