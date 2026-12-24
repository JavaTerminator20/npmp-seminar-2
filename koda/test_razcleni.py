"""
Postopni testi za zetoni() in razcleni() iz program.py.

Zagon (v mapi koda/):
    uv run python test_razcleni.py         obvezne stopnje 0-6
    uv run python test_razcleni.py 3       samo stopnje 0-3
    uv run python test_razcleni.py 8       tudi neobvezni stopnji 7 in 8
    uv run python test_razcleni.py 3 -v    izpiše tudi uspešne teste

Stopnje se izvajajo po vrsti. Pri prvi stopnji z neuspešnim
testom se izvajanje ustavi, ker višje stopnje gradijo na nižjih.

Oblika drevesa:
    ('spr', ime)   ('not', x)   ('and', levo, desno)   ('or', levo, desno)

Pri napačnem vhodu test pričakuje izjemo NAPAKA. Druga vrsta
izjeme (TypeError, IndexError, RecursionError ...) šteje kot
neuspeh: razčlenjevalnik napake ni opazil sam, ampak se je sesul.
"""

import signal
import sys

from prevajalnik import zetoni, razcleni

NAPAKA = ValueError        # če preideš na SyntaxError, spremeni tukaj
ZADNJA_OBVEZNA = 6
CASOVNA_OMEJITEV = 2       # sekunde na test; ujame neskončne zanke


# ---------------------------------------------------------------
# Kratki konstruktorji za pričakovana drevesa
# ---------------------------------------------------------------

def S(ime):
    return ("spr", ime)


def N(x):
    return ("not", x)


def A(levo, desno):
    return ("and", levo, desno)


def O(levo, desno):
    return ("or", levo, desno)


def veriga(op, imena):
    """Levo asociativna veriga: veriga(A, ['a','b','c']) = A(A(a, b), c)."""
    drevo = S(imena[0])
    for ime in imena[1:]:
        drevo = op(drevo, S(ime))
    return drevo


def negacije(k, x):
    """k-krat negiran x."""
    for _ in range(k):
        x = N(x)
    return x


def xor(x, y):
    """XOR, kot ga predlaga načrt: (x & !y) | (!x & y)."""
    return O(A(x, N(y)), A(N(x), y))


a, b, c, d = S("a"), S("b"), S("c"), S("d")

DOLGA = [f"x{i}" for i in range(200)]   # za dolge verige


# ---------------------------------------------------------------
# Testi po stopnjah
#   ("zetoni", vhod, [dovoljen_izhod, ...])
#   ("ok",     vhod, pricakovano_drevo)
#   ("napaka", vhod)
# ---------------------------------------------------------------

STOPNJE = [
    ("leksikalna analiza (zetoni)", [
        ("zetoni", "a", [["a"]]),
        ("zetoni", "", [[]]),
        ("zetoni", "   ", [[]]),
        ("zetoni", "  a  ", [["a"]]),
        ("zetoni", "abc_1", [["abc_1"]]),          # večznakovno ime s številko
        ("zetoni", "_x", [["_x"]]),                # ime z podčrtajem na začetku
        ("zetoni", "a&b", [["a", "&", "b"]]),      # brez presledkov
        ("zetoni", "a\t&\nb", [["a", "&", "b"]]),  # tabulator, nova vrstica
        ("zetoni", "!(a|b)", [["!", "(", "a", "|", "b", ")"]]),
        ("zetoni", "(((a)))", [["(", "(", "(", "a", ")", ")", ")"]]),
        ("zetoni", "a^b", [["a", "^", "b"]]),
        # && in || morata biti en žeton. Dovoljeno je, da ju zetoni
        # že pretvori v & in |, če se odločiš za to.
        ("zetoni", "a&&b", [["a", "&&", "b"], ["a", "&", "b"]]),
        ("zetoni", "a||b", [["a", "||", "b"], ["a", "|", "b"]]),
        ("zetoni", "~a", [["~", "a"], ["!", "a"]]),
    ]),

    ("spremenljivka", [
        ("ok", "a", a),
        ("ok", "A", S("A")),
        ("ok", "abc", S("abc")),
        ("ok", "x1", S("x1")),
        ("ok", "_x", S("_x")),
        ("ok", "Vhod_2", S("Vhod_2")),
        ("ok", "   a   ", a),
        ("napaka", ""),              # prazen vhod
        ("napaka", "   "),           # samo presledki = prazen seznam žetonov
        ("napaka", "&"),             # operator brez operandov
        ("napaka", "|"),
        ("napaka", ")"),
        ("napaka", "a b"),           # dve imeni brez operatorja
        ("napaka", "a b c"),
    ]),

    ("negacija", [
        ("ok", "!a", N(a)),
        ("ok", "! a", N(a)),
        ("ok", "!!a", N(N(a))),
        ("ok", "!!!a", N(N(N(a)))),
        ("ok", "! ! a", N(N(a))),
        ("ok", "!x1", N(S("x1"))),
        ("ok", "!" * 200 + "a", negacije(200, a)),   # globoka rekurzija
        ("napaka", "!"),             # negacija brez operanda (konec vhoda!)
        ("napaka", "!!"),
        ("napaka", "a!"),            # negacija za imenom
        ("napaka", "!&"),
        ("napaka", "!)"),
        ("napaka", "a !b"),
    ]),

    ("konjunkcija", [
        ("ok", "a & b", A(a, b)),
        ("ok", "a&b", A(a, b)),
        ("ok", "a & b & c", A(A(a, b), c)),            # levo asociativno
        ("ok", "a & b & c & d", A(A(A(a, b), c), d)),
        ("ok", "a & a", A(a, a)),
        ("ok", "!a & b", A(N(a), b)),                  # ! veže močneje kot &
        ("ok", "a & !b", A(a, N(b))),
        ("ok", "!a & !b", A(N(a), N(b))),
        ("ok", "!!a & b", A(N(N(a)), b)),
        ("ok", " & ".join(DOLGA), veriga(A, DOLGA)),   # dolga veriga
        ("napaka", "a &"),           # manjka desni operand (konec vhoda!)
        ("napaka", "& a"),           # manjka levi operand
        ("napaka", "a & & b"),
        ("napaka", "a & b &"),
        ("napaka", "a & !"),
        ("napaka", "a b & c"),
        ("napaka", "a & b c"),
    ]),

    ("disjunkcija in prioriteta", [
        ("ok", "a | b", O(a, b)),
        ("ok", "a | b | c", O(O(a, b), c)),            # levo asociativno
        ("ok", "a & b | c", O(A(a, b), c)),            # & veže močneje kot |
        ("ok", "a | b & c", O(a, A(b, c))),
        ("ok", "a & b | c & d", O(A(a, b), A(c, d))),
        ("ok", "a | b & c | d", O(O(a, A(b, c)), d)),
        ("ok", "a & b & c | d", O(A(A(a, b), c), d)),
        ("ok", "!a | b", O(N(a), b)),
        ("ok", "a & !b | c", O(A(a, N(b)), c)),        # test iz načrta
        ("ok", "!a | !b & c", O(N(a), A(N(b), c))),
        ("ok", " | ".join(DOLGA), veriga(O, DOLGA)),   # dolga veriga
        ("napaka", "a |"),
        ("napaka", "| a"),
        ("napaka", "a | | b"),
        ("napaka", "a & | b"),
        ("napaka", "a | & b"),
        ("napaka", "a | b c"),
        ("napaka", "a | !"),
    ]),

    ("oklepaji", [
        ("ok", "(a)", a),                     # oklepaj ne doda vozlišča
        ("ok", "((a))", a),
        ("ok", "(a & b)", A(a, b)),
        ("ok", "(a | b) & c", A(O(a, b), c)),          # oklepaj povozi prioriteto
        ("ok", "a & (b | c)", A(a, O(b, c))),
        ("ok", "a & (b & c)", A(a, A(b, c))),          # desno gnezdenje
        ("ok", "(a | b) & (c | d)", A(O(a, b), O(c, d))),
        ("ok", "!(a & b)", N(A(a, b))),
        ("ok", "!(a)", N(a)),
        ("ok", "(!a)", N(a)),
        ("ok", "!(!a | b)", N(O(N(a), b))),
        ("ok", "((a | b) & c) | d", O(A(O(a, b), c), d)),
        ("ok", "a | (b)", O(a, b)),
        ("ok", "(" * 100 + "a" + ")" * 100, a),        # globoko gnezdenje
        ("napaka", "("),
        ("napaka", ")"),
        ("napaka", "()"),            # prazen oklepaj
        ("napaka", "(a"),            # manjka zaklepaj
        ("napaka", "a)"),            # odvečen zaklepaj
        ("napaka", "(a | b"),
        ("napaka", "a | b)"),
        ("napaka", "(a))"),
        ("napaka", "((a)"),
        ("napaka", ")a("),
        ("napaka", "a (b)"),         # oklepaj takoj za imenom
        ("napaka", "(a)(b)"),
        ("napaka", "(a) b"),
        ("napaka", "!()"),
        ("napaka", "(& a)"),
        ("napaka", "(a &)"),
        ("napaka", "(|)"),
    ]),

    ("alternativni zapisi: && || ~", [
        ("ok", "a && b", A(a, b)),
        ("ok", "a&&b", A(a, b)),
        ("ok", "a || b", O(a, b)),
        ("ok", "~a", N(a)),
        ("ok", "~~a", N(N(a))),
        ("ok", "!~a", N(N(a))),
        ("ok", "a && b || c", O(A(a, b), c)),
        ("ok", "a || b && c", O(a, A(b, c))),
        ("ok", "a & b && c", A(A(a, b), c)),           # mešani zapisi
        ("ok", "~(a || b) && c", A(N(O(a, b)), c)),
        ("napaka", "a &&"),
        ("napaka", "|| a"),
        ("napaka", "a && || b"),
        ("napaka", "~"),
        ("napaka", "a ~ b"),
        ("napaka", "a &&& b"),       # postane a && & b
        ("napaka", "a ||| b"),
    ]),

    # ---- neobvezno ---------------------------------------------

    # Načrt predlaga, da a ^ b razčleniš kot (a & !b) | (!a & b).
    # Prioriteto ^ glede na & in | izbereš sam, zato testi
    # uporabljajo samo primere, ki od te izbire niso odvisni.
    ("XOR (^)", [
        ("ok", "a ^ b", xor(a, b)),
        ("ok", "!a ^ b", xor(N(a), b)),
        ("ok", "(a & b) ^ c", xor(A(a, b), c)),
        ("ok", "a ^ (b | c)", xor(a, O(b, c))),
        ("napaka", "a ^"),
        ("napaka", "^ a"),
        ("napaka", "a ^ ^ b"),
    ]),

    # Zdajšnji zetoni() neznane znake tiho izpusti, zato
    # "a $" postane ['a'] in se razčleni brez napake.
    # Za to stopnjo moraš spremeniti funkcijo zetoni.
    ("strogost leksikalne analize", [
        ("napaka", "a $"),
        ("napaka", "1a"),
        ("napaka", "a & b;"),
        ("napaka", "a?"),
        ("napaka", "a + b"),
        ("napaka", "a & 1"),
    ]),
]


# ---------------------------------------------------------------
# Izvajanje
# ---------------------------------------------------------------

class PrekoracenCas(Exception):
    pass


def _alarm(signum, frame):
    raise PrekoracenCas()


def kratko(x, n=110):
    s = repr(x)
    return s if len(s) <= n else s[: n - 3] + "..."


def poklici(f, *args):
    """Pokliče f s časovno omejitvijo (samo Linux/macOS)."""
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(CASOVNA_OMEJITEV)
    try:
        return f(*args)
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)


def izvedi(test):
    """Vrne None, če je test uspešen, sicer opis napake."""
    vrsta, vhod = test[0], test[1]

    if vrsta == "zetoni":
        dovoljeno = test[2]
        try:
            dobljeno = poklici(zetoni, vhod)
        except PrekoracenCas:
            return f"zetoni se ni končal v {CASOVNA_OMEJITEV} s"
        except Exception as e:
            return f"zetoni je vrgel {type(e).__name__}: {e}"
        if dobljeno in dovoljeno:
            return None
        if len(dovoljeno) == 1:
            return f"pričakovano {dovoljeno[0]}, dobljeno {dobljeno}"
        return f"pričakovano eno od {dovoljeno}, dobljeno {dobljeno}"

    try:
        dobljeno = poklici(lambda v: razcleni(zetoni(v)), vhod)
    except PrekoracenCas:
        return (f"ni se končalo v {CASOVNA_OMEJITEV} s "
                f"(neskončna zanka? se glava premakne?)")
    except NAPAKA as e:
        if vrsta == "napaka":
            return None
        return f"pričakovano drevo, dobljen {type(e).__name__}: {e}"
    except Exception as e:
        if vrsta == "napaka":
            return (f"pričakovan {NAPAKA.__name__}, "
                    f"dobljen {type(e).__name__}: {e}")
        return f"pričakovano drevo, dobljen {type(e).__name__}: {e}"

    if vrsta == "napaka":
        return f"pričakovan {NAPAKA.__name__}, dobljeno drevo {kratko(dobljeno)}"

    pricakovano = test[2]
    if dobljeno != pricakovano:
        return ("napačno drevo\n"
                f"        pričakovano: {kratko(pricakovano)}\n"
                f"        dobljeno:    {kratko(dobljeno)}")
    return None


def main():
    argumenti = sys.argv[1:]
    podrobno = "-v" in argumenti
    stevilke = [int(x) for x in argumenti if x.isdigit()]
    do = stevilke[0] if stevilke else ZADNJA_OBVEZNA
    do = min(do, len(STOPNJE) - 1)

    for st, (ime, testi) in enumerate(STOPNJE[: do + 1]):
        oznaka = " (neobvezno)" if st > ZADNJA_OBVEZNA else ""
        print(f"\nStopnja {st}: {ime}{oznaka}")

        neuspesni = 0
        for test in testi:
            opis = izvedi(test)
            if opis is None:
                if podrobno:
                    print(f"  ✓ {kratko(test[1], 50)}")
            else:
                neuspesni += 1
                print(f"  ✗ {kratko(test[1], 50)}\n      {opis}")

        print(f"  uspešnih: {len(testi) - neuspesni}/{len(testi)}")
        if neuspesni:
            print(f"\nPopravi stopnjo {st}, preden nadaljuješ.")
            sys.exit(1)

    print(f"\nVse stopnje 0-{do} so uspešne.")


if __name__ == "__main__":
    main()
