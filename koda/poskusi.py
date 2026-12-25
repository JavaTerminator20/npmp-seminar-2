"""
poskusi.py — vsi poskusi za poročilo (korak 6 v plan_detail.md).

Zagon (v mapi koda/):
    uv run poskusi.py              vsi poskusi; mapa results/ se najprej izbriše
    uv run poskusi.py 3 4          samo poskusa 3 in 4; ostalo v results/ ostane
    uv run poskusi.py --seznam     izpiše seznam poskusov

Vsak poskus je ena funkcija poskus_N() in ustvari datoteke s predpono pN_:
    results/tabele/          CSV s številkami (v poročilo prepisuj od tod, ne iz terminala)
    results/slike/           PDF slike, široke 117 mm (širina besedila v predlogi svmult)
    results/modeli/          generirani modeli .ant
    results/parametri.json   uporabljeni parametri in različice orodij

Kje v poročilu:
    poskus 1  Tabeli 1 in 2        poskus 3  Slika 2, Tabela 3
    poskus 2  Slika 1              poskus 4  Slika 3
    poskus 5  graf vezja XOR (Metodologija; številko slike določi vrstni red v besedilu)

Nov poskus dodaš tako, da napišeš funkcijo poskus_N() in jo vpišeš v slovar POSKUSI
na koncu datoteke. Simulacije so deterministične, zato zgodovine zagonov ne hranimo.
"""

import csv
import itertools
import json
import platform
import shutil
import sys
import time
import traceback
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                      # slike gredo samo v datoteke, okna ne odpiramo
import matplotlib.pyplot as plt
import numpy as np
import roadrunner
import tellurium as te
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from prevajalnik import expression_to_antimony, get_nor_gate_list, izracunaj
from simulate import (preveri, sumna_rezerva,
                      ALPHA, ALPHA0, KD, N, DELTA, VHOD_HIGH, VHOD_LOW, PRAG, T_SIM)

# ============================================================================
# 0. NASTAVITVE
# ============================================================================

MAPA = Path(__file__).resolve().parent
RES = MAPA / "results"
TABELE, SLIKE, MODELI = RES / "tabele", RES / "slike", RES / "modeli"
USTVARJENO = []                            # datoteke, ki jih je ustvaril ta zagon

# --- testna vezja (korak 5 v načrtu). Vsako vezje ima en ali več izhodov: (oznaka, izraz).
# Zdaj imajo vsa vezja en izhod. Vezje z več izhodi bi prevedli kot neodvisna vezja (vrat si izhodi ne delijo).
VEZJA = {
    "NOT":   [("y", "!a")],
    "AND":   [("y", "a & b")],
    "OR":    [("y", "a | b")],
    "XOR":   [("y", "(a & !b) | (!a & b)")],
    "MAJ3":  [("y", "(a & b) | (a & c) | (b & c)")],     # večinska vrata: izhod je 1, če sta vsaj dva vhoda 1
    "tri_vhodi": [("y", "a | (b & !c)")],
}
XOR = VEZJA["XOR"][0][1]
TEST_VEZJE = "a | b | c | d"
VHODNI_STOLPCI = ["a", "b", "c"]           # stolpci vhodov v CSV (neuporabljen vhod ostane prazen)

# --- nastavitve posameznih poskusov
TOL_USTALITVE = 0.05                       # izhod je ustaljen, ko ostane znotraj 5 % največje ravni alpha/delta
CASOVNI_POTEK_PRIKAZ = [(0, 0), (1, 0)]    # kombinaciji vhodov na sliki 1 (v CSV so vse štiri)
CAS_RISANJA = 8.0                          # h; do kam narišemo sliko 1 (številke so izračunane do T_SIM)
N_TABELA = [1, 2, 3, 4, 5]                 # Hillov koeficient v tabeli 3
N_FINO = [1 + 0.25 * i for i in range(17)]     # gostejša mreža n za sliko 2b: 1, 1.25, ..., 5
GLOBINE = range(1, 11)                     # dolžine verige NOT v poskusu 4
N_VERIGA = [1, 2, 3]                       # n, ki jih narišemo na sliki 3a (v CSV so vsi iz N_TABELA)
X_OBNOVA = np.arange(0, 40.01, 0.25)       # nM; vhodi v verigo 10 vrat (slika 3b)
K_OBNOVA = [2, 4, 6]                       # po koliko stopnjah narišemo izhod (slika 3b)

# --- slog slik: ena modra rampa za urejene količine (n, k, stopnja vrat), modra in oranžna za dve seriji;
# barve se ločijo tudi pri barvni slepoti, besedilo pa ni nikoli v barvi serije
SIRINA = 117 / 25.4                        # širina besedila v svmult (117 mm) v palcih; slike so 1:1
TEKST, TEKST2 = "#191919", "#666666"       # primarno in sekundarno črnilo
MREZA, OS = "#e7e7e7", "#c2c2c2"
MODRA, ORANZNA = "#257de0", "#f47230"      # kategorialni mesti 1 in 2
RAMPA = ["#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]       # modra rampa: svetla = malo, temna = veliko
BARVA_N = {n: RAMPA[n - 1] for n in range(1, 6)}                    # n = 1..5 je povsod enako obarvan


# ============================================================================
# 1. POMOŽNE FUNKCIJE
# ============================================================================

def nastavi_slog():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 7.5,
        "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
        "text.color": TEKST, "axes.labelcolor": TEKST2, "xtick.color": TEKST2, "ytick.color": TEKST2,
        "axes.edgecolor": OS, "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.axisbelow": True, "grid.color": MREZA, "grid.linewidth": 0.6,
        "xtick.major.size": 3, "ytick.major.size": 3,
        "lines.linewidth": 1.5, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
        "legend.frameon": False, "mathtext.default": "regular",
        "pdf.fonttype": 42,                # pisave TrueType v PDF (založnik ne mara Type 3)
    })


def slo(x):
    """Število z decimalno vejico, kot v besedilu poročila."""
    return f"{x:g}".replace(".", ",")


def slo_osi(*osi):
    """Oznake na oseh z decimalno vejico."""
    for os_ in osi:
        for os_xy in (os_.xaxis, os_.yaxis):
            os_xy.set_major_formatter(FuncFormatter(lambda v, _: slo(v)))


def referenca(os_, y):
    """Vodoravna referenčna črta (prag): črtkana, v sekundarni barvi. Ime in številko dopišemo z os_.text()."""
    os_.axhline(y, color=TEKST2, lw=1.0, ls=(0, (6, 4)), zorder=2)


def _oblika(x):
    return f"{x:.6g}" if isinstance(x, (float, np.floating)) else str(x)


def shrani_csv(ime, stolpci, vrstice):
    """Zapiše seznam slovarjev v results/tabele/<ime>.csv (decimalna pika, 6 značilnih mest)."""
    TABELE.mkdir(parents=True, exist_ok=True)
    pot = TABELE / f"{ime}.csv"
    with open(pot, "w", newline="", encoding="utf-8") as f:
        pisec = csv.writer(f)
        pisec.writerow(stolpci)
        for vrstica in vrstice:
            pisec.writerow([_oblika(vrstica[s]) for s in stolpci])
    USTVARJENO.append(pot)


def shrani_sliko(fig, ime):
    SLIKE.mkdir(parents=True, exist_ok=True)
    pot = SLIKE / f"{ime}.pdf"
    # brez datuma ustvarjanja v PDF, da je datoteka pri vsakem zagonu bajtno enaka
    fig.savefig(pot, bbox_inches="tight", pad_inches=0.03, metadata={"CreationDate": None})
    plt.close(fig)
    USTVARJENO.append(pot)


def shrani_model(ime, koda):
    MODELI.mkdir(parents=True, exist_ok=True)
    pot = MODELI / f"{ime}.ant"
    pot.write_text(koda + "\n", encoding="utf-8")
    USTVARJENO.append(pot)


def ime_datoteke(vezje, oznaka):
    """Vezje z enim izhodom -> 'XOR'; z več izhodi -> '<vezje>_<oznaka izhoda>'."""
    return vezje if len(VEZJA[vezje]) == 1 else f"{vezje}_{oznaka}"


def analiziraj(izraz):
    """Prevede izraz in vrne vse, kar poskusi rabijo o vezju (model, vhodi, izhod, vrata, globina)."""
    koda, izhod, vhodi, drevo = expression_to_antimony(izraz)
    _, netlista = get_nor_gate_list(drevo)
    globine = {}                           # globina vrat = 1 + največja globina njihovih vhodov
    for g, vhodi_vrat in netlista:         # vhod vezja ima globino 0, vrata so v topološkem vrstnem redu
        globine[g] = 1 + max(globine.get(x, 0) for x in vhodi_vrat)
    return {"koda": koda, "izhod": izhod, "vhodi": vhodi, "drevo": drevo, "netlista": netlista,
            "globine": globine, "vrat": len(netlista), "globina": globine.get(izhod, 0)}


def narisi_vezje(izraz):
    """Graf vezja: stolpec = globina gena, puščica z ravnim koncem = represija (vhod utiša gen)."""
    v = analiziraj(izraz)
    nivo = {x: 0 for x in v["vhodi"]} | v["globine"]       # vhodi vezja so v stolpcu 0
    stolpci = {}                                           # globina -> imena genov v tem stolpcu
    for ime, n in nivo.items():
        stolpci.setdefault(n, []).append(ime)
    xy = {}
    for n, imena in stolpci.items():
        for i, ime in enumerate(imena):
            xy[ime] = (n, (len(imena) - 1) / 2 - i)        # stolpec je navpično na sredini

    vrstic = max(len(s) for s in stolpci.values())
    fig, os_ = plt.subplots(figsize=(SIRINA, 0.55 * vrstic + 0.3))
    os_.axis("off")
    os_.set_xlim(-0.4, len(stolpci) - 0.6)
    os_.set_ylim(-vrstic / 2, vrstic / 2)
    for g, vhodi in v["netlista"]:
        for x in vhodi:                                    # puščica od vhoda x do gena g
            os_.annotate("", xy=xy[g], xytext=xy[x], zorder=1,
                         arrowprops=dict(arrowstyle="-[,widthB=0.4,lengthB=0", color=TEKST2,
                                         lw=0.8, shrinkA=9, shrinkB=9))
    for ime, (x, y) in xy.items():
        barva = ORANZNA if ime == v["izhod"] else RAMPA[0] if ime in v["vhodi"] else "white"
        os_.text(x, y, ime, ha="center", va="center", zorder=3,
                 bbox=dict(boxstyle="round,pad=0.3", fc=barva, ec=TEKST2, lw=0.8))
    return fig


def vrat_po_pravilih(drevo):
    """Število vrat po preslikovalnih pravilih (razdelek 2.4 v načrtu): NOT = 1, OR = 2, AND = 3 gene."""
    vrsta = drevo[0]
    if vrsta == "spr":
        return 0
    if vrsta == "not":
        return 1 + vrat_po_pravilih(drevo[1])
    cena = 2 if vrsta == "or" else 3
    return cena + vrat_po_pravilih(drevo[1]) + vrat_po_pravilih(drevo[2])


def prenos(x, n):
    """Ustaljeno stanje izhoda enega vrata NOT pri konstantnem vhodu x"""
    return (ALPHA / (1 + (x / KD) ** n) + ALPHA0) / DELTA


def naklon(x, n):
    """Odvod funkcije prenos() po x (za x > 0)."""
    u = (x / KD) ** n
    return -(ALPHA / DELTA) * n * u / x / (1 + u) ** 2


def fiksna_tocka(n):
    """Rešitev enačbe prenos(x) = x. Funkcija pada, zato je rešitev ena sama; iščemo jo z bisekcijo."""
    lo, hi = 0.0, (ALPHA + ALPHA0) / DELTA
    for _ in range(100):
        sredina = (lo + hi) / 2
        if prenos(sredina, n) > sredina:
            lo = sredina
        else:
            hi = sredina
    return (lo + hi) / 2


def razmerje(min1, max0):
    return min1 / max0 if max0 > 0 else float("inf")


# ============================================================================
# 2. POSKUSI
# ============================================================================

def poskus_1():
    """Pravilnost, šumna rezerva in cena prevoda šestih vezij (Tabeli 1 in 2)."""
    tabela, povzetek, skupaj = [], [], {}
    for ime, izhodi in VEZJA.items():
        for oznaka, izraz in izhodi:
            v = analiziraj(izraz)
            shrani_model(ime_datoteke(ime, oznaka), v["koda"])
            vrstice = preveri(izraz, izpis=False)
            for vr in vrstice:
                biti = dict(zip(v["vhodi"], vr["vhodi"]))
                tabela.append({"vezje": ime, "izhod": oznaka, **{s: biti.get(s, "") for s in VHODNI_STOLPCI},
                               "pricakovano": vr["pricakovano"], "dobljeno": vr["dobljeno"],
                               "izhod_nM": vr["izhod_nM"]})
            min1, max0, rezerva = sumna_rezerva(vrstice)
            po_pravilih = vrat_po_pravilih(v["drevo"])         # neodvisno preverjanje prevajalnika
            if po_pravilih != v["vrat"]:
                print(f"   OPOZORILO: {izraz}: prevajalnik je ustvaril {v['vrat']} vrat, pravila dajo {po_pravilih}")
            # TODO (neobvezno): ko v prevajalnik dodaš memoizacijo, sem dodaj stolpec vrat_z_memoizacijo
            povzetek.append({"vezje": ime, "izhod": oznaka, "izraz": izraz,
                             "vrat": v["vrat"], "globina": v["globina"], "vrat_po_pravilih": po_pravilih,
                             "vrstic": len(vrstice),
                             "pravilnih": sum(vr["dobljeno"] == vr["pricakovano"] for vr in vrstice),
                             "min1_nM": min1, "max0_nM": max0, "rezerva_nM": rezerva,
                             "razmerje_1_0": razmerje(min1, max0)})
            skupaj[ime] = skupaj.get(ime, 0) + v["vrat"]
    shrani_csv("p1_pravilnostne_tabele",
               ["vezje", "izhod", *VHODNI_STOLPCI, "pricakovano", "dobljeno", "izhod_nM"], tabela)
    shrani_csv("p1_povzetek",
               ["vezje", "izhod", "izraz", "vrat", "globina", "vrat_po_pravilih", "vrstic", "pravilnih",
                "min1_nM", "max0_nM", "rezerva_nM", "razmerje_1_0"], povzetek)
    for p in povzetek:                     # samo pregled; v poročilo številke prepisuj iz CSV
        print(f"   {p['vezje']:<22}{p['izhod']:<3} pravilnih {p['pravilnih']}/{p['vrstic']}"
              f"   rezerva {p['rezerva_nM']:7.3f} nM   vrat {p['vrat']:>2}  globina {p['globina']}")
    for ime, izhodi in VEZJA.items():      # vezje z več izhodi: izhodi si vrat ne delijo
        if len(izhodi) > 1:
            print(f"   {ime}: skupaj {skupaj[ime]} vrat (vsota vseh izhodov)")


def poskus_2():
    """Časovni potek vseh signalov v vezju XOR iz ničelnega začetnega stanja (Slika 1)."""
    v = analiziraj(XOR)
    imena, izhod = [g for g, _ in v["netlista"]], v["izhod"]
    j_izhod = imena.index(izhod)
    r = te.loada(v["koda"])
    tol = TOL_USTALITVE * ALPHA / DELTA
    poteki, vrstice = {}, []
    for kombo in itertools.product([0, 1], repeat=len(v["vhodi"])):
        r.resetToOrigin()                  # vsi signali spet na 0
        for ime, bit in zip(v["vhodi"], kombo):
            r.setValue(ime, VHOD_HIGH if bit else VHOD_LOW)
        rez = np.array(r.simulate(0, T_SIM, 20001, selections=["time"] + imena))   # 20001 točk
        t, vsi = rez[:, 0], rez[:, 1:]
        y = vsi[:, j_izhod]
        koncna = y[-1]
        izven = np.flatnonzero(np.abs(y - koncna) > tol)           # trenutki, ko izhod še ni ustaljen
        prek = max(0.0, float((y - koncna).max()))                 # največje preseganje končne vrednosti
        nad_pragom = np.flatnonzero(y > PRAG)
        poteki[kombo] = (t, vsi)
        vrstice.append({**{ime: bit for ime, bit in zip(v["vhodi"], kombo)},
                        "pricakovano": izracunaj(v["drevo"], dict(zip(v["vhodi"], kombo))),
                        "koncna_nM": koncna,
                        "prekoracitev_nM": prek if prek > 1e-6 else 0.0,
                        "cas_do_praga_h": t[nad_pragom[0]] if nad_pragom.size else "",
                        "cas_ustalitve_h": t[izven[-1] + 1] if izven.size else 0.0})
    shrani_csv("p2_ustalitev_xor", [*v["vhodi"], "pricakovano", "koncna_nM", "prekoracitev_nM",
                                    "cas_do_praga_h", "cas_ustalitve_h"], vrstice)

    # --- slika 1: po ena plošča za vsako prikazano kombinacijo vhodov
    fig, osi = plt.subplots(1, 2, figsize=(SIRINA, 2.5), sharey=True, layout="constrained")
    for os_, kombo, oznaka in zip(osi, CASOVNI_POTEK_PRIKAZ, "ab"):
        t, vsi = poteki[kombo]
        m = t <= CAS_RISANJA
        for j, g in enumerate(imena):      # vrata, obarvana po stopnji (globini)
            if g != izhod:
                os_.plot(t[m], vsi[m, j], color=RAMPA[min(v["globine"][g], 5) - 1], lw=1.0)
        y = vsi[:, j_izhod]
        os_.plot(t[m], y[m], color=ORANZNA, lw=1.8, zorder=3)      # izhod vezja izpostavljen
        referenca(os_, PRAG)
        vhodi_txt = ", ".join(f"{i} = {b}" for i, b in zip(v["vhodi"], kombo))
        pric = izracunaj(v["drevo"], dict(zip(v["vhodi"], kombo)))
        os_.set_title(f"({oznaka}) {vhodi_txt}; pričakovan izhod {pric}", loc="left", fontsize=7.5)
        os_.set_xlim(0, CAS_RISANJA)
        os_.set_xlabel("čas [h]")
        if pric == 0:                      # izbruh izhoda, preden ga zadržijo represorji
            i = int(np.argmax(y[m]))
            os_.text(t[i] + 0.35, y[i] + 1.0, "izhod y", color=TEKST, ha="left", va="bottom")
        else:
            os_.text(CAS_RISANJA, y[-1] + 1.5, "izhod y", color=TEKST, ha="right", va="bottom")
    osi[0].set_ylim(0, 60)
    osi[0].set_ylabel("koncentracija [nM]")
    osi[1].text(CAS_RISANJA, PRAG + 1.0, f"prag {slo(PRAG)} nM", color=TEKST2, ha="right", va="bottom")
    slo_osi(*osi)
    globine = sorted({d for g, d in v["globine"].items() if g != izhod})
    rocaji = [Line2D([0], [0], color=RAMPA[min(d, 5) - 1], lw=1.4, label=f"stopnja {d}") for d in globine]
    rocaji.append(Line2D([0], [0], color=ORANZNA, lw=1.8, label=f"izhod (stopnja {v['globina']})"))
    fig.legend(handles=rocaji, loc="outside lower center", ncol=len(rocaji), columnspacing=1.2, handlelength=1.6)
    shrani_sliko(fig, "p2_casovni_potek_xor")
    for vr in vrstice:
        print(f"   vhodi {[vr[i] for i in v['vhodi']]}: končna {vr['koncna_nM']:7.3f} nM, "
              f"ustalitev {vr['cas_ustalitve_h']:.2f} h")


def poskus_3():
    """Vpliv Hillovega koeficienta n na delovanje vezij (Slika 2 in Tabela 3)."""
    # (1) tabela: vsa vezja pri n = 1..5
    vrstice = []
    for n in N_TABELA:
        for ime, izhodi in VEZJA.items():
            for oznaka, izraz in izhodi:
                rez = preveri(izraz, n=float(n), izpis=False)
                min1, max0, rezerva = sumna_rezerva(rez)
                vrstice.append({"n": n, "vezje": ime, "izhod": oznaka, "min1_nM": min1, "max0_nM": max0,
                                "rezerva_nM": rezerva, "razmerje_1_0": razmerje(min1, max0),
                                "pravilnih": sum(x["dobljeno"] == x["pricakovano"] for x in rez),
                                "vrstic": len(rez)})
    shrani_csv("p3_vpliv_n", ["n", "vezje", "izhod", "min1_nM", "max0_nM", "rezerva_nM",
                              "razmerje_1_0", "pravilnih", "vrstic"], vrstice)

    # (2) gostejša mreža n samo za XOR (za sliko 2b)
    fino = []
    for n in N_FINO:
        rez = preveri(XOR, n=float(n), izpis=False)
        min1, max0, rezerva = sumna_rezerva(rez)
        fino.append({"n": n, "min1_nM": min1, "max0_nM": max0, "rezerva_nM": rezerva,
                     "pravilnih": sum(x["dobljeno"] == x["pricakovano"] for x in rez)})
    shrani_csv("p3_vpliv_n_xor_fino", ["n", "min1_nM", "max0_nM", "rezerva_nM", "pravilnih"], fino)

    # (3) prenosna krivulja enega vrata NOT: simulacija in formula iz razdelka 2.2
    x_mreza = np.linspace(0, 100, 101)
    krivulje, prenos_vrstice = {}, []
    vrata = analiziraj("!a")
    for n in N_TABELA:
        r = te.loada(expression_to_antimony("!a", n=float(n))[0])
        y_sim = []
        for x in x_mreza:
            r.resetToOrigin()
            r.setValue("a", float(x))
            r.simulate(0, T_SIM, 1000)
            y_sim.append(r.getValue(vrata["izhod"]))
        krivulje[n] = np.array(y_sim)
        for x, ys in zip(x_mreza, y_sim):
            prenos_vrstice.append({"n": n, "a_nM": x, "y_sim_nM": ys, "y_formula_nM": prenos(x, n),
                                   "razlika_nM": ys - prenos(x, n)})
    shrani_csv("p3_prenosna_krivulja", ["n", "a_nM", "y_sim_nM", "y_formula_nM", "razlika_nM"], prenos_vrstice)

    # --- slika 2: (a) prenosna krivulja vrat NOT, (b) izhodni ravni vezja XOR
    fig, (osa, osb) = plt.subplots(1, 2, figsize=(SIRINA, 2.5), layout="constrained")
    osa.plot([0, 55], [0, 55], color=TEKST2, lw=1.0, ls=(0, (6, 4)), zorder=1)
    osa.text(30, 26, "y = x", color=TEKST2, ha="left", va="top", rotation=45, rotation_mode="anchor")
    for n in N_TABELA:
        osa.plot(x_mreza, krivulje[n], color=BARVA_N[n], lw=1.5, label=f"n = {n}")
    osa.set_xlim(0, 60)
    osa.set_ylim(0, 55)
    osa.set_aspect("equal", adjustable="box")      # enako merilo: diagonala je res 45 stopinj
    osa.set_anchor("N")
    osa.set_xlabel("vhod a [nM]")
    osa.set_ylabel("izhod y v ustaljenem stanju [nM]")
    osa.set_title("(a) vrata NOT", loc="left", fontsize=7.5)
    osa.legend(loc="upper right")

    n_f = [x["n"] for x in fino]
    on_f, off_f = [x["min1_nM"] for x in fino], [x["max0_nM"] for x in fino]
    xor_t = [x for x in vrstice if x["vezje"] == "XOR"]
    osb.fill_between(n_f, off_f, on_f, color=MODRA, alpha=0.10, lw=0)          # rezerva = pas med ravnema
    osb.plot(n_f, on_f, color=MODRA, lw=1.5)
    osb.plot(n_f, off_f, color=ORANZNA, lw=1.5)
    for barva, stolpec in ((MODRA, "min1_nM"), (ORANZNA, "max0_nM")):          # točke = vrstice tabele 3
        osb.plot([x["n"] for x in xor_t], [x[stolpec] for x in xor_t], "o", ms=5,
                 color=barva, mec="white", mew=1.0, zorder=4)
    referenca(osb, PRAG)
    osb.text(5.05, PRAG * 1.1, f"prag {slo(PRAG)} nM", color=TEKST2, ha="right", va="bottom")
    osb.set_yscale("log")
    osb.set_xlim(0.9, 5.1)
    osb.set_ylim(0.07, 110)
    osb.set_yticks([0.1, 1, 10, 100])
    osb.set_xlabel("Hillov koeficient n")
    osb.set_ylabel("izhod vezja XOR [nM]")
    osb.set_title("(b) vezje XOR", loc="left", fontsize=7.5)
    osb.text(3.0, 9.0, "šumna rezerva", color=TEKST, ha="center", va="center")
    osb.legend(handles=[Line2D([0], [0], color=MODRA, lw=1.5, label="najnižji izhod za 1"),
                        Line2D([0], [0], color=ORANZNA, lw=1.5, label="najvišji izhod za 0")],
               loc="center right")
    slo_osi(osa, osb)
    shrani_sliko(fig, "p3_vpliv_n")

    print("   XOR:  n   min1    max0   rezerva  pravilnih")
    for x in xor_t:
        print(f"        {x['n']:>2} {x['min1_nM']:7.2f} {x['max0_nM']:7.2f} {x['rezerva_nM']:8.2f}"
              f"   {x['pravilnih']}/{x['vrstic']}")
    print(f"   prenosna krivulja: največje odstopanje simulacije od formule "
          f"{max(abs(x['razlika_nM']) for x in prenos_vrstice):.2e} nM")


def poskus_4():
    """Obnova signala: rezerva v odvisnosti od globine verige NOT (Slika 3)."""
    # (1) veriga k vrat NOT (k = 1..10) pri nominalnih vhodih 0 in 100 nM, za več n
    verige = []
    for n in N_TABELA:
        for k in GLOBINE:
            min1, max0, rezerva = sumna_rezerva(preveri("!" * k + "a", n=float(n), izpis=False))
            verige.append({"n": n, "globina": k, "min1_nM": min1, "max0_nM": max0, "rezerva_nM": rezerva})
    shrani_csv("p4_rezerva_globina", ["n", "globina", "min1_nM", "max0_nM", "rezerva_nM"], verige)

    # (2) fiksna točka vrat NOT, kjer je prenos(x) = x. Če je |naklon| > 1, se vsaka stopnja odmakne
    # od nje (signal se obnavlja); če je < 1, se stopnje približujejo fiksni točki in signal zamre.
    fiksne = []
    for n in N_TABELA:
        x = fiksna_tocka(n)
        rez = [z["rezerva_nM"] for z in verige if z["n"] == n]
        fiksne.append({"n": n, "x_zvezda_nM": x, "abs_naklon": abs(naklon(x, n)),
                       "obnavlja": "da" if abs(naklon(x, n)) > 1 else "ne",
                       "rezerva_k10_deljena_s_k9": rez[-1] / rez[-2]})
    shrani_csv("p4_fiksne_tocke", ["n", "x_zvezda_nM", "abs_naklon", "obnavlja", "rezerva_k10_deljena_s_k9"], fiksne)

    # (3) veriga 10 vrat (n = N): izhod vsake stopnje pri vhodih od 0 do 40 nM (oslabljeni vhodi)
    v = analiziraj("!" * 10 + "a")         # g1 je prva stopnja, g10 deseta
    imena = [g for g, _ in v["netlista"]]
    r = te.loada(v["koda"])
    odziv, sled = {k: [] for k in range(1, 11)}, []
    for a in X_OBNOVA:
        r.resetToOrigin()
        r.setValue("a", float(a))
        r.simulate(0, T_SIM, 1000)
        for k, g in enumerate(imena, start=1):
            odziv[k].append(r.getValue(g))
            sled.append({"vhod_nM": a, "stopnja": k, "nivo_nM": odziv[k][-1]})
    shrani_csv("p4_obnova_stopnje", ["vhod_nM", "stopnja", "nivo_nM"], sled)

    # --- slika 3: (a) rezerva proti globini, (b) izhod po k stopnjah proti vhodu
    x_zv = fiksna_tocka(N)
    fig, (osa, osb) = plt.subplots(1, 2, figsize=(SIRINA, 2.5), layout="constrained")
    for n in N_VERIGA:
        k = [z["globina"] for z in verige if z["n"] == n]
        rez = [z["rezerva_nM"] for z in verige if z["n"] == n]
        osa.plot(k, rez, "-o", ms=4.5, color=BARVA_N[n], mec="white", mew=0.8)
        osa.text(k[-1] + 0.3, rez[-1], f"n = {n}", color=TEKST, ha="left", va="center")
    osa.set_xlim(0.5, 11.8)
    osa.set_ylim(0, 55)
    osa.set_xticks([2, 4, 6, 8, 10])
    osa.set_xlabel("globina verige NOT")
    osa.set_ylabel("šumna rezerva [nM]")
    osa.set_title("(a) rezerva proti globini", loc="left", fontsize=7.5)

    osb.plot([x_zv, x_zv], [0, x_zv], color=TEKST2, lw=1.0, ls=(0, (6, 4)), zorder=2)   # od osi do fiksne točke
    osb.plot([x_zv], [x_zv], "o", ms=5, color=TEKST2, mec="white", mew=1.0, zorder=5)    # skozi njo gredo vse krivulje
    osb.text(x_zv - 0.6, x_zv + 1.0, f"x* =\n{slo(round(x_zv, 1))} nM", color=TEKST2, ha="right", va="bottom")
    osb.plot(X_OBNOVA, X_OBNOVA, color=TEKST2, lw=1.0, zorder=1, label="a")     # brez vrat (k = 0): izhod = vhod
    for barva, k in zip(RAMPA[-len(K_OBNOVA):], K_OBNOVA):
        osb.plot(X_OBNOVA, odziv[k], color=barva, lw=1.5, label="!" * k + "a")     # g_k v verigi = izraz s k negacijami
    osb.set_xlim(0, 40)
    osb.set_ylim(0, 55)
    osb.set_xlabel("vhod a [nM]")
    osb.set_ylabel("izhod po k stopnjah [nM]")
    osb.set_title(f"(b) izhod po k stopnjah, n = {slo(N)}", loc="left", fontsize=7.5)
    osb.legend(loc="lower right")
    slo_osi(osa, osb)
    shrani_sliko(fig, "p4_obnova_signala")

    for f in fiksne:
        print(f"   n={f['n']}: x*={f['x_zvezda_nM']:6.2f} nM  |naklon|={f['abs_naklon']:.2f}  "
              f"obnavlja: {f['obnavlja']:<2}  rezerva(k=10)/rezerva(k=9)={f['rezerva_k10_deljena_s_k9']:.3f}")


def poskus_5():
    """Zgradba vezja XOR kot graf genov (slika v Metodologiji)."""
    shrani_sliko(narisi_vezje(TEST_VEZJE), "test")


# ============================================================================
# 3. ZAGON
# ============================================================================

POSKUSI = {1: poskus_1, 2: poskus_2, 3: poskus_3, 4: poskus_4, 5: poskus_5}


def zapisi_parametre():
    RES.mkdir(parents=True, exist_ok=True)
    podatki = {
        "ALPHA_nM_na_h": ALPHA, "ALPHA0_nM_na_h": ALPHA0, "KD_nM": KD, "N": N, "DELTA_na_h": DELTA,
        "VHOD_HIGH_nM": VHOD_HIGH, "VHOD_LOW_nM": VHOD_LOW, "PRAG_nM": PRAG, "T_SIM_h": T_SIM,
        "TOL_USTALITVE": TOL_USTALITVE,
        "verzije": {"python": platform.python_version(), "tellurium": te.__version__,
                    "roadrunner": roadrunner.__version__, "numpy": np.__version__,
                    "matplotlib": matplotlib.__version__},
    }
    (RES / "parametri.json").write_text(json.dumps(podatki, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv):
    if {"--seznam", "-h", "--help"} & set(argv):
        for st, poskus in POSKUSI.items():
            print(f"  {st}  {poskus.__doc__.splitlines()[0]}")
        return 0
    try:
        izbrani = [int(a) for a in argv]
    except ValueError:
        print("Uporaba: uv run poskusi.py [--seznam] [številke poskusov]")
        return 2
    neznani = [st for st in izbrani if st not in POSKUSI]
    if neznani:
        print(f"Neznani poskusi: {neznani}. Veljavni: {list(POSKUSI)}")
        return 2

    if not izbrani:                        # poln zagon: začnemo s čisto mapo results/
        izbrani = list(POSKUSI)
        assert RES.name == "results" and RES.parent == MAPA
        shutil.rmtree(RES, ignore_errors=True)
    for mapa in (TABELE, SLIKE, MODELI):
        mapa.mkdir(parents=True, exist_ok=True)

    nastavi_slog()
    zapisi_parametre()
    napake, zacetek = [], time.perf_counter()
    for st in izbrani:
        print(f"[poskus {st}] {POSKUSI[st].__doc__.splitlines()[0]}")
        t0 = time.perf_counter()
        try:
            POSKUSI[st]()
        except Exception:                  # napaka v enem poskusu ne ustavi ostalih
            traceback.print_exc()
            napake.append(st)
        print(f"   ({time.perf_counter() - t0:.1f} s)")

    print(f"\nUstvarjene datoteke ({len(USTVARJENO)}), skupaj {time.perf_counter() - zacetek:.1f} s:")
    for pot in sorted(USTVARJENO):
        print("  ", pot.relative_to(MAPA))
    if napake:
        print(f"\nNAPAKE v poskusih: {napake}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
