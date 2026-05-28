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

# ── Datos de prueba (semilla fija para reproducibilidad) ───────────────
np.random.seed(7)

SERIES = sp.norm.rvs(loc=60_000, scale=7_000, size=32).tolist()
START_YEAR, START_MONTH = 2022, 6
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

# ── Figura: 2x2 grid ──────────────────────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(16, 12))
fig.suptitle("Estimador de ahorro — validacion visual", fontsize=14, fontweight="bold", y=1.01)
fig.subplots_adjust(hspace=0.50, wspace=0.30)
# Aplanar para indexar igual que antes: axes[0]=hist, axes[1]=proj, axes[2]=dist, axes[3]=diag
axes = axes.flatten()

COLOR_POS   = "#2ecc71"   # verde
COLOR_NEG   = "#e74c3c"   # rojo
COLOR_HIST  = "#3498db"   # azul historico
COLOR_PROJ  = "#9b59b6"   # violeta proyeccion
COLOR_BAND  = "#d7bde2"   # violeta claro para banda
COLOR_P50   = "#6c3483"   # violeta oscuro para P50

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 1 — Resumen historico
# ══════════════════════════════════════════════════════════════════════
ax1 = axes[0]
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

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 2 — Proyeccion: descomposicion de la incertidumbre
# ══════════════════════════════════════════════════════════════════════
ax2 = axes[1]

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
ax2.set_title("Proyeccion — volatilidad vs. escasez de datos", fontsize=11, pad=8)
ax2.set_ylabel("Ahorro proyectado (ARS)")
ax2.legend(fontsize=7.5, loc="lower left")
ax2.grid(axis="y", alpha=0.3, zorder=0)
ax2.spines[["top","right"]].set_visible(False)

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 3 — Distribucion de probabilidad
# ══════════════════════════════════════════════════════════════════════
ax3 = axes[2]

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

# ══════════════════════════════════════════════════════════════════════
# GRAFICO 4 — Diagnostico de incertidumbre: volatilidad vs datos
# ══════════════════════════════════════════════════════════════════════
ax4 = axes[3]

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

# ── Mostrar ────────────────────────────────────────────────────────────
plt.tight_layout()
plt.show()
