"""Simulador de créditos: cuadro de amortización (sistema francés o alemán)."""

from flask import Blueprint, render_template, request

from plataforma.auth import modulo_requerido

MODULO = {
    "nombre": "Simulador de créditos",
    "descripcion": "Calculá cuotas y el cuadro de amortización de un préstamo.",
    "icono": "🧮",
    "orden": 3,
}

bp = Blueprint("finanzas_simulador_creditos", __name__, template_folder="templates")


def _simular(monto, tasa_anual, plazo_meses, sistema):
    i = tasa_anual / 100 / 12  # tasa mensual
    filas, saldo = [], float(monto)

    if sistema == "aleman":
        amortizacion = monto / plazo_meses
        for n in range(1, plazo_meses + 1):
            interes = saldo * i
            cuota = amortizacion + interes
            saldo -= amortizacion
            filas.append({"n": n, "cuota": cuota, "interes": interes,
                          "capital": amortizacion, "saldo": max(saldo, 0)})
    else:  # francés: cuota fija
        if i > 0:
            cuota = monto * i / (1 - (1 + i) ** -plazo_meses)
        else:
            cuota = monto / plazo_meses
        for n in range(1, plazo_meses + 1):
            interes = saldo * i
            capital = cuota - interes
            saldo -= capital
            filas.append({"n": n, "cuota": cuota, "interes": interes,
                          "capital": capital, "saldo": max(saldo, 0)})

    total_pagado = sum(f["cuota"] for f in filas)
    return {
        "filas": filas,
        "total_pagado": total_pagado,
        "total_intereses": total_pagado - monto,
        "primera_cuota": filas[0]["cuota"] if filas else 0,
        "ultima_cuota": filas[-1]["cuota"] if filas else 0,
    }


@bp.route("/")
@modulo_requerido("finanzas.simulador_creditos")
def index():
    monto = request.args.get("monto", type=int)
    tasa = request.args.get("tasa", type=float)
    plazo = request.args.get("plazo", type=int)
    sistema = request.args.get("sistema", "frances")

    resultado = None
    if monto and monto > 0 and tasa is not None and tasa >= 0 and plazo and 0 < plazo <= 600:
        resultado = _simular(monto, tasa, plazo, sistema)

    return render_template("simulador_creditos.html", resultado=resultado,
                           monto=monto, tasa=tasa, plazo=plazo, sistema=sistema)
