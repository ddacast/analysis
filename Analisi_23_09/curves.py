# curves.py
"""
Curva Vpc -> DOD e interpolazione lineare.
Valori default (tipici TPPL/Enersys, indicativi): Vpc a circuito aperto.
"""

# (Vpc, DOD%) — ordinati in decrescente per Vpc
CURVA_VPC_DOD = [
    (2.12, 0),
    (2.10, 10),
    (2.08, 20),
    (2.04, 40),
    (1.96, 60),
    (1.92, 80),
    (1.90, 90),
    (1.88, 100),
]
CURVA_VPC_DOD.sort(key=lambda x: x[0], reverse=True)


def interp_dod_from_vpc(vpc: float, table=CURVA_VPC_DOD) -> float:
    """
    Interpola DOD% dato il Vpc (Volt per cella) usando la tabella.
    - Clamp sui bordi
    - Interpolazione lineare tra i punti
    """
    if not table:
        return 0.0
    if vpc >= table[0][0]:
        return table[0][1]
    if vpc <= table[-1][0]:
        return table[-1][1]
    for (v1, d1), (v2, d2) in zip(table, table[1:]):
        if v2 <= vpc <= v1:
            t = (v1 - vpc) / (v1 - v2)
            return d1 + t * (d2 - d1)
    # fallback (non dovresti arrivarci)
    return table[-1][1]
