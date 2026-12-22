import tellurium as te

# Antimony model je navaden niz v Pythonu (trojni narekovaji).
koda = """
model not_vrata
    tvorba_y:     -> y ; alpha/(1 + (a/Kd)^n) + alpha0 ;
    razgradnja_y: y -> ; delta * y ;

    alpha = 50; alpha0 = 0.1; Kd = 10; n = 3; delta = 1;
    a = 0;
    y = 0;
end
"""

r = te.loada(koda)

for a in (0, 100):
    r.resetToOrigin()
    r.a = a
    rez = r.simulate(0, 200, 1000)
    print(rez.colnames)  # enkrat poglej, kako se imenujejo stolpci
    print(f"a = {a:3d}  ->  y = {r.getValue('y'):.3f}")
