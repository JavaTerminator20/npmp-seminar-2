import tellurium as te
from prevajalnik import expression_to_antimony, get_nor_gate_list, to_antimony, razcleni, zetoni
import itertools

VHOD_HIGH = 100
VHOD_LOW = 0
PRAG = 10
T_SIM = 100        # čas simulacije

def preveri(ant, vhodi, izhod, funkcija):
    """funkcija: npr. lambda a, b: a ^ b"""
    r = te.loada(ant)
    vrstice = []
    for kombinacija in itertools.product([0, 1], repeat=len(vhodi)):
        r.resetToOrigin()
        for ime, bit in zip(vhodi, kombinacija):
            r.setValue(ime, VHOD_HIGH if bit else VHOD_LOW)
        r.simulate(0, T_SIM, 1000)
        y = r.getValue(izhod)
        dobljeno = 1 if y > PRAG else 0
        vrstice.append({
            'vhodi': kombinacija,
            'izhod_nM': y,
            'dobljeno': dobljeno,
            'pricakovano': int(funkcija(*kombinacija)),
        })

    # izpiši rezultate v obliki tabele
    print(f"{' '.join(vhodi):<12} {'dobljeno':>9} {'pričakovano':>12} {'izhod [nM]':>11}")
    for v in vrstice:
        bits = ' '.join(str(b) for b in v['vhodi'])
        print(f"{bits:<12} {v['dobljeno']:>9} {v['pricakovano']:>12} {v['izhod_nM']:>11.3f}")
    pravilni = sum(v['dobljeno'] == v['pricakovano'] for v in vrstice)
    print(f"Pravilnih: {pravilni}/{len(vrstice)} ({pravilni / len(vrstice):.0%})")
    # ---------------------------------------------------------------------------------------------

    return vrstice

# Antimony model je navaden niz v Pythonu (trojni narekovaji).
strg  = "a | b | c"
koda, output, vhodi = expression_to_antimony(strg, n=3, Kd=10, alpha=50, alpha0=0.1, delta=1, ime='vezje')
out = preveri(koda, vhodi, output, lambda a, b, c: a or b or c)

exit(0)

r = te.loada(koda)
r.resetToOrigin()
r.a = 1000                    # nastavimo vrednost spremenljivke a
r.b = 0                    # nastavimo vrednost spremenljivke b
r.c = 0                    # nastavimo vrednost spremenljivke c
rez = r.simulate(0, 200, 1000)
print(rez.colnames)  # enkrat poglej, kako se imenujejo stolpci
print(f"a = {r.a}  ->  b = {r.b}  ->  c = {r.c}  ->    {output} = {r.getValue(output):.3f}")



