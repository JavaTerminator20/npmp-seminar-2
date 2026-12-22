import tellurium as te
import re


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

# Hiter ročni preizkus: izpiši žetone in drevo za en niz.
if __name__ == "__main__":
    strg  = "(a & !b) | c"
    print(zetoni(strg))
    print(razcleni(zetoni(strg)))