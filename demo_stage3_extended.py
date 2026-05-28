"""Demo extendido Etapa 3 - 12 meses (parametrico) y 24 meses (empirico)."""
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from scipy import stats as sp
from services.reliability import ReliabilityService

SEP  = "-" * 58
SEP2 = "=" * 58

# Sin semilla fija — datos distintos en cada ejecucion

# 12 meses: normal con P(mes negativo) ~ 35%
series_12 = sp.norm.rvs(loc=25_000, scale=70_000, size=12).tolist()

# 24 meses: skew-normal con sesgo muy alto (a=10) — claramente no gaussiano
series_24 = sp.skewnorm.rvs(a=10, loc=5_000, scale=75_000, size=24).tolist()


def print_series(series: list[float], label: str):
    vals = [f"{v:>8,.0f}" for v in series]
    print(f"\n  {label}:")
    for i in range(0, len(vals), 6):
        print("    " + "  ".join(vals[i:i+6]))


def demo(series: list[float], targets: list[float], title: str):
    svc    = ReliabilityService(series)
    report = svc.compute()

    print(f"\n{SEP2}")
    print(f"  {title}")
    print(SEP2)

    print_series(series, "Serie de ahorros (ARS)")

    # -- Paso 1: estadisticas --
    print(f"\n  {'PASO 1 - Estadisticas basicas':^54}")
    print(SEP)
    print(f"  N meses          : {report.n_months}")
    print(f"  % meses positivos: {report.pct_positive:>11.1f}%")
    print(SEP)
    print(f"  [Varianza = {report.variance:,.0f} ARS^2]")
    print(f"   sqrt(varianza)")
    print(f"  Desvio estandar  : ${report.std_dev:>12,.0f}  <- ahorro tipico varia +/- este monto")
    print(f"   std / |media|")
    print(f"  CV               :  {report.cv:>11.1%}  -> {report.stability_label}")
    print(f"   std / sqrt(n)   -> IC 95%")
    print(SEP)

    # -- IC 95% --
    print(f"\n  {'IC 95% para la media (t-Student, ddof=n-1)':^54}")
    print(SEP)
    print(f"  Limite inferior  : ${report.ci_lower:>12,.0f}")
    print(f"  Media estimada   : ${report.mean:>12,.0f}")
    print(f"  Limite superior  : ${report.ci_upper:>12,.0f}")
    print(f"  Interpretacion   : con 95% de confianza, el ahorro")
    print(f"                     promedio real esta entre")
    print(f"                     ${report.ci_lower:,.0f} y ${report.ci_upper:,.0f}")
    print(SEP)

    # -- Paso 2: modelo --
    print(f"\n  {'PASO 2 - Nivel del modelo':^54}")
    print(SEP)
    print(f"  Nivel activo     : {report.model_level.value.upper()}")
    print(f"  Distribucion     : {report.distribution_name}")
    if report.months_to_upgrade > 0:
        print(f"  Faltan           : {report.months_to_upgrade} meses para pasar a EMPIRICAL")
    else:
        print(f"  Ya en modo       : EMPIRICAL (ajuste automatico)")

    fit = report._fit
    if report.distribution_name == "normal":
        loc, scale = fit.params
        print(f"  Parametros MLE   : loc={loc:,.0f}  scale={scale:,.0f}")
        print(f"  effective_scale  : ${report.effective_scale:,.0f}  == std_dev (ddof=1)")
        print(f"  Cadena           : varianza -> std_dev -> scale -> prob")
    else:
        params_str = "  ".join(f"{p:.2f}" for p in fit.params)
        print(f"  Parametros MLE   : {params_str}")
        print(f"  (el 'scale' interno puede ser un numero sin sentido intuitivo)")
        print(f"  std_dev muestral : ${report.std_dev:,.0f}  (ddof=1, para CV e IC)")
        print(f"  effective_scale  : ${report.effective_scale:,.0f}  = fit.frozen.std()")
        print(f"  Cadena           : varianza -> std_dev -> CV, IC")
        print(f"                     datos -> MLE -> dist. ajustada -> effective_scale -> prob")
    print(SEP)

    # -- Demostrar prob_reaching y prob_around con effective_scale --
    es = report.effective_scale
    p_around, lo, hi = report.prob_around(report.mean)
    print(f"\n  {'Uso de effective_scale para pedir probabilidades':^54}")
    print(SEP)
    print(f"  effective_scale = ${es:,.0f}")
    print(f"  media           = ${report.mean:,.0f}")
    print(f"  P(ahorro >= media - 1*ES) = {report.prob_reaching(report.mean - es)*100:.1f}%")
    print(f"  P(ahorro >= media)        = {report.prob_reaching(report.mean)*100:.1f}%")
    print(f"  P(ahorro >= media + 1*ES) = {report.prob_reaching(report.mean + es)*100:.1f}%")
    print(f"  P(ahorro ≈ media) [entre ${lo:,.0f} y ${hi:,.0f}] = {p_around*100:.1f}%")
    print(SEP)

    # -- Paso 3: probabilidades --
    print(f"\n  {'PASO 3 - Probabilidades':^54}")
    print(SEP)
    print(f"  {'Objetivo':>12}   {'P(ahorro >= obj)':>16}   Barra")
    print(SEP)
    for t in targets:
        p   = report.prob_reaching(t)
        bar = "#" * int(p * 24)
        print(f"  ${t:>10,.0f}   {p*100:>5.1f}%            [{bar:<24}]")
    print(SEP)


targets_12 = [-30_000, 0, 30_000, 60_000, 90_000, 120_000, 150_000]
targets_24 = [-10_000, 0, 20_000, 50_000, 80_000, 120_000, 160_000]

demo(series_12, targets_12, "ESCENARIO A: 12 meses - modelo PARAMETRICO (normal)")
demo(series_24, targets_24, "ESCENARIO B: 24 meses - modelo EMPIRICO (no gaussiano)")
