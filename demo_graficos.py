"""Demo de graficos matplotlib — validacion visual previa a Streamlit."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
from scipy import stats as sp
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter

from services.reliability import ReliabilityService
from services.projection  import ProjectionService
from services.phases      import detect_phases

# ── Datos de prueba: 3 fases de 12 meses (semilla fija) ───────────────
np.random.seed(7)

PHASE_SIZE = 12
_phase1 = sp.norm.rvs(loc=60_000, scale=40_000, size=PHASE_SIZE)  # alta variabilidad
_phase2 = sp.norm.rvs(loc=60_000, scale=7_000,  size=PHASE_SIZE)  # baja variabilidad
_phase3 = sp.norm.rvs(loc=60_000, scale=40_000, size=PHASE_SIZE)  # alta variabilidad de nuevo
SERIES = np.concatenate([_phase1, _phase2, _phase3]).tolist()

START_YEAR, START_MONTH = 2022, 1
HORIZON = 6

MESES = ["Ene","Feb","Mar","Abr","May","Jun",
         "Jul","Ago","Sep","Oct","Nov","Dic"]

def mes_label(year, month):
    return f"{MESES[month-1]} {str(year)[-2:]}"

def month_offset(start_year, start_month, offset):
    total = (start_month - 1) + offset
    return start_year + total // 12, (total % 12) + 1

def ars(x, pos):
    """Formateador de eje Y en ARS abreviado."""
    if abs(x) >= 1_000:
        return f"${x/1_000:.0f}k"
    return f"${x:.0f}"

fmt_ars = FuncFormatter(ars)

# ── Servicios ──────────────────────────────────────────────────────────
svc_rel = ReliabilityService(SERIES)
report  = svc_rel.compute()

svc_proj = ProjectionService(SERIES, START_YEAR, START_MONTH)
result   = svc_proj.project(HORIZON)

COLOR_POS   = "#2ecc71"   # verde
COLOR_NEG   = "#e74c3c"   # rojo
COLOR_HIST  = "#3498db"   # azul historico
COLOR_PROJ  = "#9b59b6"   # violeta proyeccion
COLOR_BAND  = "#d7bde2"   # violeta claro para banda
COLOR_P50   = "#6c3483"   # violeta oscuro para P50

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 1 — Resumen historico
# ══════════════════════════════════════════════════════════════════════
fig, ax1 = plt.subplots(figsize=(14, 6))
n   = len(SERIES)
xs  = np.arange(n)
labels_hist = [mes_label(*month_offset(START_YEAR, START_MONTH, i)) for i in range(n)]
colors_bar  = [COLOR_POS if v >= 0 else COLOR_NEG for v in SERIES]

bars = ax1.bar(xs, SERIES, color=colors_bar, edgecolor="white", linewidth=0.5, zorder=3)
ax1.axhline(0, color="black", linewidth=0.8, zorder=2)
ax1.axhline(report.mean, color="#e67e22", linewidth=1.5, linestyle="--",
            zorder=2, label=f"Promedio ${report.mean/1_000:.0f}k")

# Sombra IC 95%
ax1.axhspan(report.ci_lower, report.ci_upper, alpha=0.12, color="#e67e22",
            label=f"IC 95% [${report.ci_lower/1_000:.0f}k – ${report.ci_upper/1_000:.0f}k]")

ax1.set_xticks(xs)
ax1.set_xticklabels(labels_hist, fontsize=8, rotation=45, ha="right")
ax1.yaxis.set_major_formatter(fmt_ars)
ax1.set_title("Historial mensual de ahorro", fontsize=11, pad=8)
ax1.set_ylabel("Ahorro neto (ARS)")
ax1.legend(fontsize=8, loc="upper left")
ax1.grid(axis="y", alpha=0.3, zorder=0)
ax1.spines[["top","right"]].set_visible(False)

patch_pos = mpatches.Patch(color=COLOR_POS, label="Ahorro positivo")
patch_neg = mpatches.Patch(color=COLOR_NEG, label="Ahorro negativo")
ax1.legend(handles=[patch_pos, patch_neg,
           mpatches.Patch(color="#e67e22", alpha=0.6, label=f"Promedio ${report.mean/1_000:.0f}k"),
           mpatches.Patch(color="#e67e22", alpha=0.2, label=f"IC 95%")],
           fontsize=8, loc="upper left")

plt.tight_layout()
plt.show()

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 2 — Proyeccion: descomposicion de la incertidumbre
# ══════════════════════════════════════════════════════════════════════
fig, ax2 = plt.subplots(figsize=(14, 6))

proj_pts   = result.projected
q_trend    = result.quality
xs_proj    = np.arange(HORIZON)
labels_proj = [mes_label(p.year, p.month) for p in proj_pts]

trend_proj  = np.array([p.trend for p in proj_pts])
sigma_total = np.array([p.sigma_pred for p in proj_pts])
sigma_vol   = np.full(HORIZON, q_trend.sigma_res)          # volatilidad: constante
sigma_datos = sigma_total - sigma_vol                       # costo de escasez: crece con k

COLOR_VOL_BAND  = "#e74c3c"   # rojo — volatilidad
COLOR_DAT_BAND  = "#95a5a6"   # gris — costo de datos
COLOR_TOT_LINE  = "#2c3e50"   # oscuro — borde total

# Banda exterior: total (σ_pred)
ax2.fill_between(xs_proj,
                 trend_proj - sigma_total, trend_proj + sigma_total,
                 alpha=0.15, color=COLOR_TOT_LINE, zorder=2, label="Total σ_pred")
ax2.plot(xs_proj, trend_proj + sigma_total,
         color=COLOR_TOT_LINE, linewidth=1, linestyle="-", zorder=3)
ax2.plot(xs_proj, trend_proj - sigma_total,
         color=COLOR_TOT_LINE, linewidth=1, linestyle="-", zorder=3)

# Banda media: costo de escasez de datos (zona entre σ_vol y σ_pred)
ax2.fill_between(xs_proj,
                 trend_proj - sigma_total, trend_proj - sigma_vol,
                 alpha=0.35, color=COLOR_DAT_BAND, zorder=3)
ax2.fill_between(xs_proj,
                 trend_proj + sigma_vol,  trend_proj + sigma_total,
                 alpha=0.35, color=COLOR_DAT_BAND, zorder=3, label="Escasez de datos")

# Banda interior: volatilidad pura (±σ_residuos, constante)
ax2.fill_between(xs_proj,
                 trend_proj - sigma_vol, trend_proj + sigma_vol,
                 alpha=0.45, color=COLOR_VOL_BAND, zorder=4, label="Volatilidad (σ residuos)")

# Linea de tendencia
ax2.plot(xs_proj, trend_proj,
         color="#c0392b", linewidth=2, linestyle="--", zorder=5, label="Tendencia")

# Puntos P50
p50_vals = np.array([p.p50 for p in proj_pts])
ax2.scatter(xs_proj, p50_vals,
            color=COLOR_PROJ, s=55, zorder=6, label="P50")

# Linea horizontal en primer P50 y sombra delta
first_p50 = float(p50_vals[0])
ax2.axhline(first_p50, color=COLOR_PROJ, linewidth=1.0, linestyle=":",
            alpha=0.6, zorder=4)
ax2.fill_between(xs_proj, first_p50, p50_vals,
                 where=p50_vals >= first_p50, alpha=0.18, color=COLOR_POS, zorder=4)
ax2.fill_between(xs_proj, first_p50, p50_vals,
                 where=p50_vals < first_p50,  alpha=0.18, color=COLOR_NEG, zorder=4)

ax2.axhline(0, color="black", linewidth=0.7, zorder=2)
ax2.set_xticks(xs_proj)
ax2.set_xticklabels(labels_proj, fontsize=8, rotation=45, ha="right")
ax2.yaxis.set_major_formatter(fmt_ars)
ax2.yaxis.set_major_locator(plt.MaxNLocator(5))
ax2.set_title("Proyeccion — volatilidad vs. escasez de datos", fontsize=11, pad=8)
ax2.set_ylabel("Ahorro proyectado (ARS)")
ax2.legend(fontsize=7.5, loc="lower left")
ax2.grid(axis="y", alpha=0.3, zorder=0)
ax2.spines[["top","right"]].set_visible(False)

band_lo = float(np.min(trend_proj - sigma_total))
band_hi = float(np.max(trend_proj + sigma_total))
pad     = (band_hi - band_lo) * 0.12
ax2.set_ylim(band_lo - pad, band_hi + pad)

plt.tight_layout()
plt.show()

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 3 — Distribucion de probabilidad
# ══════════════════════════════════════════════════════════════════════
fig, ax3 = plt.subplots(figsize=(14, 6))

fit    = report._fit.frozen
mu     = report.mean
sigma  = report.effective_scale

# Rango del eje X: mu ± 4*sigma, o que cubra el 0 si hay negativos
x_lo = min(mu - 4 * sigma, mu - 1.5 * sigma, -sigma)
x_hi = mu + 4 * sigma
xs_curve = np.linspace(x_lo, x_hi, 400)
ys_curve = fit.pdf(xs_curve)

ax3.plot(xs_curve, ys_curve, color="#2c3e50", linewidth=2, zorder=4)

# Consulta 1 — "Al menos $X": área a la derecha de target_1
target_1 = mu                   # ejemplo: el promedio
p1       = report.prob_reaching(target_1)
mask1    = xs_curve >= target_1
ax3.fill_between(xs_curve, ys_curve, where=mask1,
                 alpha=0.45, color=COLOR_POS, zorder=3,
                 label=f"Al menos ${target_1/1_000:.0f}k  →  {p1*100:.1f}%")
ax3.axvline(target_1, color=COLOR_POS, linewidth=1.5, linestyle="--", zorder=5)

# Consulta 2 — "Aproximadamente $X": área ±1σ alrededor de target_2
target_2           = mu + 0.5 * sigma   # ejemplo: un poco por encima del promedio
p2, lo2, hi2       = report.prob_around(target_2)
mask2 = (xs_curve >= lo2) & (xs_curve <= hi2)
ax3.fill_between(xs_curve, ys_curve, where=mask2,
                 alpha=0.50, color="#3498db", zorder=3,
                 label=f"Aprox. ${target_2/1_000:.0f}k (±1σ)  →  {p2*100:.1f}%")
ax3.axvline(target_2, color="#3498db", linewidth=1.5, linestyle="--", zorder=5)
ax3.axvline(lo2,      color="#3498db", linewidth=0.8, linestyle=":",  zorder=5)
ax3.axvline(hi2,      color="#3498db", linewidth=0.8, linestyle=":",  zorder=5)

# P90 — valor garantizado con 90% de probabilidad: P(ahorro >= v90) = 0.90
v90        = float(fit.ppf(0.10))   # percentil 10 de la dist. = cola izquierda del 10%
COLOR_P90  = "#8e44ad"
mask_p90   = xs_curve <= v90
ax3.fill_between(xs_curve, ys_curve, where=mask_p90,
                 alpha=0.55, color=COLOR_P90, zorder=3,
                 label=f"90% prob. ahorrar al menos ${v90/1_000:.0f}k")
ax3.axvline(v90, color=COLOR_P90, linewidth=1.8, linestyle="--", zorder=5)
ax3.annotate(f"${v90/1_000:.0f}k\n(P90)", xy=(v90, 0), xytext=(0, -22),
             textcoords="offset points", ha="center", fontsize=7.5, color=COLOR_P90)

# Referencia en x=0
ax3.axvline(0, color="black", linewidth=0.8, zorder=2)

# Anotaciones de los límites ±1σ
ax3.annotate(f"${lo2/1_000:.0f}k", xy=(lo2, 0), xytext=(0, -14),
             textcoords="offset points", ha="center", fontsize=7.5, color="#3498db")
ax3.annotate(f"${hi2/1_000:.0f}k", xy=(hi2, 0), xytext=(0, -14),
             textcoords="offset points", ha="center", fontsize=7.5, color="#3498db")

ax3.xaxis.set_major_formatter(fmt_ars)
ax3.set_yticks([])
ax3.set_title("Distribucion del ahorro mensual — consultas de probabilidad", fontsize=11, pad=8)
ax3.set_xlabel("Ahorro mensual (ARS)")
ax3.set_ylabel("Densidad")
ax3.legend(fontsize=8.5, loc="upper right")
ax3.grid(axis="x", alpha=0.2, zorder=0)
ax3.spines[["top","right","left"]].set_visible(False)

# Info del modelo en el grafico
model_txt = f"Modelo: {report.distribution_name}  |  n={report.n_months}  |  σ efectivo=${sigma/1_000:.0f}k"
ax3.text(0.01, 0.97, model_txt, transform=ax3.transAxes,
         fontsize=7.5, color="gray", va="top")

plt.tight_layout()
plt.show()

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 4 — Diagnostico de incertidumbre: volatilidad vs datos
# ══════════════════════════════════════════════════════════════════════
fig, ax4 = plt.subplots(figsize=(14, 6))

q           = result.quality
proj_pts    = result.projected
ks          = np.arange(1, HORIZON + 1)
sigma_preds = np.array([p.sigma_pred for p in proj_pts])
sigma_extra = sigma_preds - q.sigma_res      # costo de la escasez de datos
factors     = sigma_preds / q.sigma_res

COLOR_VOL  = "#e74c3c"   # rojo — volatilidad inherente
COLOR_DAT  = "#95a5a6"   # gris — costo de escasez de datos

# Barras apiladas: base = sigma_res, extra = diferencia por factor geometrico
ax4.bar(ks, [q.sigma_res] * HORIZON,
        color=COLOR_VOL, alpha=0.80, label=f"Volatilidad (σ residuos = ${q.sigma_res/1_000:.0f}k)",
        zorder=3)
ax4.bar(ks, sigma_extra,
        bottom=[q.sigma_res] * HORIZON,
        color=COLOR_DAT, alpha=0.70, label="Costo por n limitado",
        zorder=3)

# Linea en sigma_res
ax4.axhline(q.sigma_res, color=COLOR_VOL, linewidth=1.5, linestyle="--", zorder=4)

# Anotar factor geometrico sobre cada barra
for k, sp_k, f in zip(ks, sigma_preds, factors):
    ax4.annotate(f"×{f:.3f}",
                 xy=(k, sp_k), xytext=(0, 5),
                 textcoords="offset points",
                 ha="center", fontsize=8, color="#2c3e50")

ax4.set_xticks(ks)
ax4.set_xticklabels([p.label for p in proj_pts], fontsize=8, rotation=30, ha="right")
ax4.yaxis.set_major_formatter(fmt_ars)
ax4.set_title("Diagnostico — origen de la incertidumbre", fontsize=11, pad=8)
ax4.set_ylabel("σ pred (ARS)")
ax4.legend(fontsize=8, loc="lower right")
ax4.grid(axis="y", alpha=0.3, zorder=0)
ax4.spines[["top","right"]].set_visible(False)

# Cuadro de diagnostico textual
vol_rel   = q.sigma_res / abs(report.mean)
factor_k6 = factors[-1]
if factor_k6 < 1.15:
    diag_causa  = "Datos suficientes"
    diag_det    = f"Factor geo. max = ×{factor_k6:.2f} ≈ 1\n→ mas meses no reduciran las bandas"
    diag_color  = "#27ae60"
else:
    diag_causa  = "Faltan datos"
    diag_det    = f"Factor geo. max = ×{factor_k6:.2f}\n→ mas meses achicaran las bandas"
    diag_color  = "#e67e22"

if vol_rel > 0.40:
    vol_txt = f"Volatilidad alta ({vol_rel:.0%} de la media)\n→ el ahorro oscila mucho por naturaleza"
else:
    vol_txt = f"Volatilidad moderada ({vol_rel:.0%} de la media)"

ax4.text(0.97, 0.97,
         f"{diag_causa}\n{diag_det}\n\n{vol_txt}",
         transform=ax4.transAxes, fontsize=8,
         va="top", ha="right",
         bbox=dict(boxstyle="round,pad=0.5", facecolor=diag_color, alpha=0.12, edgecolor=diag_color))

plt.tight_layout()
plt.show()

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 5 — σ_pred relativo al fin de cada fase (misma proyeccion)
#
# La tendencia es la ACTUAL (regresion sobre toda la serie).
# Para cada fase se calcula sigma_res como std de los residuos de esa
# fase respecto a esa tendencia comun. Asi el promedio de ahorro es
# siempre el actual; solo cambia la dispersion segun la fase.
# El factor geometrico usa n_current para que el horizonte sea identico.
# ══════════════════════════════════════════════════════════════════════
n_current = len(SERIES)

phases = detect_phases(SERIES, min_phase=6, max_phases=5)

# Regresion actual (referencia fija de tendencia y factor geometrico)
_arr    = np.array(SERIES, dtype=float)
_x_full = np.arange(n_current, dtype=float)
_slope_cur, _intercept_cur, *_ = sp.linregress(_x_full, _arr)
_x_bar_cur = float(_x_full.mean())
_ss_x_cur  = float(np.sum((_x_full - _x_bar_cur) ** 2))

def _sigma_pred_current_geo(sigma_res: float, k: int) -> float:
    """σ_pred con factor geometrico actual y sigma_res inyectado."""
    x_proj = n_current - 1 + k
    factor = np.sqrt(1 + 1 / n_current + (x_proj - _x_bar_cur) ** 2 / _ss_x_cur)
    return sigma_res * float(factor)

# Colores: rojo para alta variabilidad, azul para baja
_alta_colors = ["#e74c3c", "#e67e22", "#c0392b"]
_baja_colors = ["#3498db", "#27ae60", "#8e44ad"]
_alta_idx = _baja_idx = 0

# Eje X: horizonte relativo (igual para todas las lineas)
target_labels = [f"+{k}" for k in range(1, HORIZON + 1)]
xs_target = np.arange(HORIZON)

vantages = []
for idx, ph in enumerate(phases):
    if ph.n < 2:
        continue

    # sigma_res de la fase = std de sus residuos respecto a la tendencia actual
    seg_x      = np.arange(ph.start_idx, ph.end_idx, dtype=float)
    seg_y      = _arr[ph.start_idx:ph.end_idx]
    seg_trend  = _intercept_cur + _slope_cur * seg_x
    sigma_res  = float(np.std(seg_y - seg_trend, ddof=1))

    if ph.label == "alta":
        color = _alta_colors[_alta_idx % len(_alta_colors)]
        _alta_idx += 1
    else:
        color = _baja_colors[_baja_idx % len(_baja_colors)]
        _baja_idx += 1

    sigmas_v = [_sigma_pred_current_geo(sigma_res, k) for k in range(1, HORIZON + 1)]
    vantages.append({
        "label":     f"Fase {idx + 1} — {ph.label} var.  (σ_res={ars(sigma_res, None)})",
        "sigmas":    sigmas_v,
        "color":     color,
        "sigma_res": sigma_res,
    })

fig, ax5 = plt.subplots(figsize=(14, 6))

# Líneas por vantage
for vd in vantages:
    ax5.plot(
        xs_target, vd["sigmas"],
        color=vd["color"], marker="o", linewidth=2.5,
        markersize=7, zorder=4, label=vd["label"]
    )
    ax5.annotate(
        ars(vd["sigmas"][0], None),
        xy=(0, vd["sigmas"][0]),
        xytext=(-10, 0), textcoords="offset points",
        fontsize=8, color=vd["color"], ha="right", va="center"
    )

# Línea horizontal de σ_res por vantage (referencia de piso)
for vd in vantages:
    ax5.axhline(vd["sigma_res"], color=vd["color"], linewidth=0.8,
                linestyle=":", alpha=0.5, zorder=2)

ax5.set_xticks(xs_target)
ax5.set_xticklabels(target_labels, fontsize=9)
ax5.yaxis.set_major_formatter(fmt_ars)
ax5.yaxis.set_major_locator(plt.MaxNLocator(5))
ax5.set_title(
    "σ_pred comparado al fin de cada fase — misma proyección relativa (k=1..HORIZON)",
    fontsize=11, pad=8
)
ax5.set_xlabel("Meses hacia adelante desde el fin de la fase")
ax5.set_ylabel("σ_pred (ARS)")
ax5.legend(fontsize=8, loc="upper right")
ax5.grid(axis="y", alpha=0.3, zorder=0)
ax5.spines[["top", "right"]].set_visible(False)

all_sigmas = [s for vd in vantages for s in vd["sigmas"]]
ax5.set_ylim(min(all_sigmas) * 0.85, max(all_sigmas) * 1.18)
ax5.set_xlim(-0.3, HORIZON - 0.7)

# ── Mostrar ────────────────────────────────────────────────────────────
plt.show()
