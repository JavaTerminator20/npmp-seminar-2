import logging
import re

import tellurium as te

log = logging.getLogger(__name__)

class Stevec:
    def __init__(self):
        self.val = 1

    def naslednji(self):
        self.val += 1
        return self.val

# Leksikalna analiza: niz razreže na žetone.
# Npr. "a & !b" -> ['a', '&', '!', 'b']; presledki se izpustijo.
def zetoni(niz):
    # ime spremenljivke | && | || | en znak izmed & | ! ( ) ~ ^
    vzorec = r'[A-Za-z_]\w*|&&|\|\||[&|!()~^]'
    return re.findall(vzorec, niz)


# Razčlenjevalnik z rekurzivnim spustom: seznam žetonov -> drevo izraza.
# Vsako pravilo slovnice je ena notranja funkcija:
#   izraz  ::= clen   ( '|' clen )*
#   clen   ::= faktor ( '&' faktor )*
#   faktor ::= '!' faktor | '(' izraz ')' | IME
# Ker izraz kliče clen in clen kliče faktor, '!' veže najmočneje,
# nato '&', nazadnje '|'.
def razcleni(zet):
    if (len(zet) == 0):
        raise ValueError("Prazna množica tokenov")

    poz = 0  # indeks žetona, ki ga trenutno beremo (skupen vsem funkcijam spodaj)

    # Vrne trenutni žeton ali None, če smo prišli do konca.
    def trenutni():
        nonlocal poz
        if poz < len(zet):
            return zet[poz]
        return None

    # "Poje" trenutni žeton in se premakne na naslednjega.
    def premakni():
        nonlocal poz
        poz += 1

        return trenutni()

    # faktor: spremenljivka, negacija ali izraz v oklepajih.
    def faktor():
        if trenutni() == None:
            raise ValueError("Pričakovan je bil faktor, dobil sem: None")

        # spremenljivka -> list drevesa
        if re.match(r'[A-Za-z_]\w*', trenutni()):
            t = trenutni()
            premakni()
            return ("spr", t)

        # negacija: '!' se nanaša na naslednji faktor (zato rekurzija)
        elif trenutni() == '!' or trenutni() == '~':
            premakni()
            return ("not", faktor())

        # oklepaj: znotraj je spet cel izraz, za njim mora priti ')'
        elif trenutni() == '(':
            premakni()
            t = izraz()

            if trenutni() == None:
                raise ValueError("Pričakovan je bil znak ')', dobil sem: None")
            elif trenutni() != ')':
                raise ValueError("Pričakovan je bil znak ')', dobil sem: " + trenutni())
            premakni()
            return t
        
        raise ValueError("nepricakovan znak: " + trenutni())

    # clen: faktorji, povezani z '&'.
    # Zanka gradi drevo v levo: a & b & c -> ((a & b) & c)
    def clen():
        levo = faktor()
        while (trenutni() == '&' or trenutni() == '&&'):
            premakni()
            desno = faktor()
            levo = ("and", levo, desno)

        return levo

    # izraz: členi, povezani z '|'. Enako kot clen, le en nivo višje.
    def izraz():
        levo = clen()
        while (trenutni() == '|' or trenutni() == '||'):
            premakni()
            desno = clen()
            levo = ("or", levo, desno)

        return levo
        

    # Začnemo pri najvišjem pravilu. Na koncu morajo biti porabljeni
    # vsi žetoni, sicer je za veljavnim izrazom še kaj odveč (npr. "a b").
    rez = izraz()

    if (trenutni() == None):
        return rez
    else:
        raise ValueError("Nekaj je narobe")

def nova_vrata(vhodi, i : Stevec, gate_list):
    gate = ("g"+str(i.val), vhodi)    #first element is output, second element is list of inputs
    gate_list.append(gate)
    i.naslednji()
    return gate[0] # we only need to return the output of this gates, since it's the input of the parent gates (in the tree)


def convert_to_nor(drevo, i, gate_list):
    type = drevo[0]

    if type == "spr":
        return drevo[1]

    elif type == "not":
        input = convert_to_nor(drevo[1], i, gate_list)
        return nova_vrata([input], i, gate_list)

    elif type == "and":                                     # recimo da je drevo tukaj: 'and', 'a', 'b'
        input = convert_to_nor(drevo[1], i, gate_list)      # drevo[1] = 'a'  -> NOR(a)
        input1 = nova_vrata([input], i, gate_list)

        input = convert_to_nor(drevo[2], i, gate_list)      # drevo[2] = 'b'  -> NOR(b)
        input2 = nova_vrata([input], i, gate_list)

        return nova_vrata([input1, input2], i, gate_list)   # NOR( NOR(a), NOR(b))  |  input1 in input2 sta outputa NOR(a) in NOR(b), ki greta kot input v ta izraz


    elif type == "or":
        input1 = convert_to_nor(drevo[1], i, gate_list)     # ce je drevo[1] = 'a', potem bo convert_to_nor vrnilo samo 'a'
        input2 = convert_to_nor(drevo[2], i, gate_list)
        
        input3 = nova_vrata([input1, input2], i, gate_list) # NOR(a, b)

        return nova_vrata([input3], i, gate_list)           # NOR( NOR (a, b))

    return ValueError("convert_to_nor had an unexpected condition")

def get_nor_gate_list(drevo):
    ''' Returns a tuple, first element is the output variable of the root expression, 
        second element is a list of tuples, where each tuple is a NOR gate, first element
        is the output var of the NOR gate, second is a list of input vars of the NOR gate.'''

    i = Stevec()
    gate_list = []

    final_output = convert_to_nor(drevo, i, gate_list)    # the output of the root expression in the expression tree (the whole logical expression)

    return final_output, gate_list

def find_inputs(gate_list):
    gate_outputs = {g for g, _ in gate_list}    # imena izhodov vrat (g1, g2, ...)
    inputs_vars = set()

    log.debug("Seznam vrat: %s", gate_list)

    for outputs, inputs in gate_list:
        log.debug("Vrata %s: vhodi %s", outputs, inputs)
        for i in inputs:
            if i not in gate_outputs:   # kar ni izhod kakih vrat, je vhod vezja
                inputs_vars.add(i)

    return sorted(inputs_vars)      # urejen seznam brez podvojenih, da je vrstni red vedno enak

def to_antimony(nor_gate_list, n=3, Kd=10, alpha=50, alpha0=0.1, delta=1, ime='vezje'):
    '''Vrne niz v jeziku Antimony, ki opisuje vezje, sestavljeno iz NOR vrat. 
        in spremenljivke, ki so vhodi vezja.'''
    
    vhodi = find_inputs(nor_gate_list)
    log.debug("Vhodi vezja: %s", vhodi)

    v = [f"model {ime}"]
    for g, represorji in nor_gate_list:    # zanka po vseh NOR vratih, prvi element je output, drugi je input aka. represorji (mnozina)
        vsota = " + ".join(f"({r}/Kd)^n" for r in represorji)   # izračun vsote za vsako NOR vrata (sestevanje vseh represorjev - inputov)
        v.append(f"    tvorba_{g}:     -> {g} ; alpha/(1 + {vsota}) + alpha0 ;")    # zapis enacbe za tvorbo
        v.append(f"    razgradnja_{g}: {g} -> ; delta * {g} ;")                     # zapis enacbe za razgradnjo
    v.append("")
    v.append(f"    alpha = {alpha}; alpha0 = {alpha0}; Kd = {Kd}; n = {n}; delta = {delta};")            # zapis parametrov
    v.append("    " + " ".join(f"{x} = 0;" for x in vhodi))                         # nastavi vhode na 0
    v.append("    " + " ".join(f"{g} = 0;" for g, _ in nor_gate_list))              # nastavi vse izhode vrat na 0
    v.append("end")
    
    koda = "\n".join(v)
    return koda, vhodi

def expression_to_antimony(expr, n=3, Kd=10, alpha=50, alpha0=0.1, delta=1, ime='vezje'):
    '''Sprejme logični izraz in vrne model v jeziku Antimony,
    izhodno spremenljivko vezja, seznam vhodnih spremenljivk in drevo izraza.
    Drevo rabimo za izračun pričakovane pravilnostne tabele (izracunaj()).

    Argumenti:
        - expr: logični izraz kot niz, npr. "a & !b | c"
        - n: Hillov koeficient (strmina preklopa med vklopom in izklopom)
        - Kd: disociacijska konstanta (prag preklopa - pri koliko represorja gen napol utihne)
        - alpha: največja hitrost produkcije (izhod, ko je vklopljen)
        - alpha0: bazalna hitrost produkcije (puščanje, ko je izklopljen)
        - delta: hitrost razgradnje (kako hitro protein razpade)
        - ime: ime generiranega modela Antimony
    '''
    
    tokens = zetoni(expr)
    tree = razcleni(tokens)
    output, nor_gate_list = get_nor_gate_list(tree)
    koda, vhodi = to_antimony(nor_gate_list, n=n, Kd=Kd, alpha=alpha, alpha0=alpha0, delta=delta, ime=ime)
    return koda, output, vhodi, tree


def izracunaj(drevo, vrednosti):
    '''Vrne logično vrednost (0 ali 1) izraza, ki ga opisuje drevo.

    Argumenta:
        - drevo: drevo izraza, kot ga vrne razcleni()
        - vrednosti: slovar {ime_vhoda: 0/1}, npr. {'a': 1, 'b': 0}
    '''
    tip = drevo[0]

    if tip == "spr":
        ime = drevo[1]
        if ime not in vrednosti:
            raise ValueError(f"Neznana vhodna spremenljivka: {ime}")
        return vrednosti[ime]

    elif tip == "not":
        return 1 - izracunaj(drevo[1], vrednosti)

    elif tip == "and":
        return izracunaj(drevo[1], vrednosti) * izracunaj(drevo[2], vrednosti)

    elif tip == "or":
        return max(izracunaj(drevo[1], vrednosti), izracunaj(drevo[2], vrednosti))

    else:
        raise ValueError(f"Neznan tip vozlišča v drevesu: {tip}")

# Hiter ročni preizkus: izpiši žetone in drevo za en niz.
if __name__ == "__main__":
    # Stikalo za izpise: DEBUG = vse, INFO = glavni koraki, WARNING = tiho.
    logging.basicConfig(level=logging.DEBUG, format="%(levelname)s [%(name)s] %(message)s")

    # strg  = "a | b | c"
    # log.info("Žetoni: %s", zetoni(strg))
    # log.info("Drevo: %s", razcleni(zetoni(strg)))
    # output, nor_gate_list = get_nor_gate_list(razcleni(zetoni(strg)))
    # log.info("Izhod vezja: %s", output)
    # log.info("Seznam vrat: %s", nor_gate_list)
    # koda, vhodneSpr = to_antimony(nor_gate_list, ime="vezje")
    # log.info("Antimony model:\n%s", koda)
    # log.info("Antimony vhodne spremenljivke:%s", vhodneSpr)

    print(izracunaj(razcleni(zetoni("a & !b | c")), {'a': 1, 'b': 0, 'c': 0}))
