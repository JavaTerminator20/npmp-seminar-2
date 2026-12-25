import tellurium as te
from prevajalnik import expression_to_antimony, izracunaj
import itertools

ALPHA   = 50.0    # nM/h   (razpon 10^-1 – 50)
ALPHA0  = 0.1     # nM/h
KD      = 10.0    # nM     (razpon 10^-2 – 250)
N       = 3.0     # –      (razpon 1 – 5)
DELTA   = 1.0     # 1/h    (razpon 10^-3 – 50)

VHOD_HIGH = 100.0 # nM     (10x nad Kd)
VHOD_LOW  = 0.0   # nM
PRAG      = ALPHA / (2 * DELTA)   # = 25.0 nM
T_SIM     = 20.0 # h — dovolj za ustalitev pri delta = 1


def preveri(izraz, n=N, Kd=KD, alpha=ALPHA, alpha0=ALPHA0, delta=DELTA,
            vhod_high=VHOD_HIGH, vhod_low=VHOD_LOW, prag=PRAG, t_sim=T_SIM, izpis=True):
    """Prevede logični izraz v vezje iz NOR vrat, ga simulira pri vseh
    kombinacijah vhodov in primerja z vrednostjo, izračunano iz drevesa izraza.

    Vhodni ravni (vhod_high, vhod_low), prag odločanja (prag) in čas simulacije
    (t_sim) so po privzetku globalne konstante zgoraj; poskusi.py jih spreminja
    pri pometanju parametrov. Z izpis=False se tabela ne izpiše v terminal."""

    koda, izhod, vhodi, drevo = expression_to_antimony(izraz, n=n, Kd=Kd, alpha=alpha, alpha0=alpha0, delta=delta, ime='vezje')

    r = te.loada(koda)
    vrstice = []
    for kombinacija in itertools.product([0, 1], repeat=len(vhodi)):
        biti = dict(zip(vhodi, kombinacija))        # npr. {'a': 1, 'b': 0, 'c': 0}
        r.resetToOrigin()
        for ime, bit in biti.items():
            r.setValue(ime, vhod_high if bit else vhod_low)     # nastavimo vrednosti vhodnihi spr. glede na kombinacijo
        r.simulate(0, t_sim, 1000)                              # izvedemo simulacijo
        y = r.getValue(izhod)                                   # preberemo vrednost izhodne spremenljivke
        dobljeno = 1 if y > prag else 0                         # preverimo, ali je dobljena vrednost logična 1 ali 0 glede na prag
        vrstice.append({
            'vhodi': kombinacija,
            'izhod_nM': y,
            'dobljeno': dobljeno,
            'pricakovano': izracunaj(drevo, biti),
        })

    # izpiši rezultate v obliki tabele -------------------------------------------------------------
    if izpis:
        print(f"Rezultati simulacije za izraz: {izraz}   (izhod vezja: {izhod})")
        print(f"{' '.join(vhodi):<12} {'dobljeno':>9} {'pričakovano':>12} {'izhod [nM]':>11}")
        for v in vrstice:
            bits = ' '.join(str(b) for b in v['vhodi'])
            print(f"{bits:<12} {v['dobljeno']:>9} {v['pricakovano']:>12} {v['izhod_nM']:>11.3f}")
        pravilni = sum(v['dobljeno'] == v['pricakovano'] for v in vrstice)
        print(f"Pravilnih: {pravilni}/{len(vrstice)} ({pravilni / len(vrstice):.0%})")
    # ---------------------------------------------------------------------------------------------

    return vrstice


def sumna_rezerva(vrstice):
    """Šumna rezerva = najnižji izhod, ki naj bi bil 1, minus najvišji izhod, ki naj bi bil 0.

    Vrne (min1, max0, rezerva) v nM. Če v tabeli ni nobene enice ali nobene
    ničle (konstantna funkcija), rezerva ni definirana in vrne nan."""
    enice = [v['izhod_nM'] for v in vrstice if v['pricakovano'] == 1]
    nicle = [v['izhod_nM'] for v in vrstice if v['pricakovano'] == 0]
    if not enice or not nicle:
        return float('nan'), float('nan'), float('nan')
    return min(enice), max(nicle), min(enice) - max(nicle)


if __name__ == "__main__":
    for izraz in ["a | b | c", "a & !b | c", "!(a & b)", "a & b", "(a & !b) | (!a & b)"]:
        preveri(izraz)
        print()



