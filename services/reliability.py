"""Metricas de confiabilidad sobre la serie de ahorros mensuales."""
from dataclasses import dataclass, field
from enum import Enum
import numpy as np
from scipy import stats as sp_stats
from scipy.optimize import brentq

_MONTH_ABBR = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
               "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

PARAMETRIC_THRESHOLD = 24
CI_LEVEL = 0.95


# ── Distribución mezcla Gaussiana ─────────────────────────────────────────────

class FrozenGaussianMixture:
    """Mezcla de k Gaussianas con interfaz compatible con frozen de scipy.

    Implementa .pdf(), .cdf(), .ppf(), .std() y .logpdf() para integrarse
    sin cambios en ReliabilityReport y en el loop de candidatos.
    """

    def __init__(self, weights: np.ndarray, means: np.ndarray, stds: np.ndarray):
        self._w  = np.asarray(weights, dtype=float)
        self._mu = np.asarray(means,   dtype=float)
        self._s  = np.asarray(stds,    dtype=float)
        self._components = [sp_stats.norm(loc=m, scale=s)
                            for m, s in zip(self._mu, self._s)]

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        return sum(w * c.pdf(x) for w, c in zip(self._w, self._components))

    def logpdf(self, x):
        return np.log(np.maximum(self.pdf(x), 1e-300))

    def cdf(self, x):
        x = np.asarray(x, dtype=float)
        return sum(w * c.cdf(x) for w, c in zip(self._w, self._components))

    def ppf(self, q: float) -> float:
        """Inversión numérica de la CDF via bisección."""
        lo = float(min(c.ppf(1e-7) for c in self._components))
        hi = float(max(c.ppf(1 - 1e-7) for c in self._components))
        return float(brentq(lambda x: self.cdf(x) - q, lo, hi, xtol=0.1))

    def std(self) -> float:
        """Desviación estándar exacta de la mezcla: sqrt(E[X²] - E[X]²)."""
        mu  = float(np.dot(self._w, self._mu))
        ex2 = float(np.dot(self._w, self._s ** 2 + self._mu ** 2))
        return float(np.sqrt(max(ex2 - mu ** 2, 0.0)))


def _em_gmm(arr: np.ndarray, k: int, n_init: int = 6, max_iter: int = 200,
            tol: float = 1e-5) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """EM para mezcla de k Gaussianas. Devuelve (weights, means, stds, loglik).

    Corre n_init inicializaciones aleatorias y retorna la de mayor verosimilitud.
    """
    rng  = np.random.default_rng(0)
    n    = len(arr)
    best_ll  = -np.inf
    best_out = None

    for _ in range(n_init):
        # Inicializar: k centros tomados al azar de los datos
        mu  = arr[rng.choice(n, k, replace=False)].copy().astype(float)
        sig = np.full(k, arr.std(ddof=1))
        w   = np.ones(k) / k
        ll_prev = -np.inf

        for _ in range(max_iter):
            # E-step: responsabilidades (k × n)
            pdfs = np.array([w[j] * sp_stats.norm.pdf(arr, mu[j], sig[j])
                             for j in range(k)])
            total = pdfs.sum(axis=0) + 1e-300
            resp  = pdfs / total                  # shape (k, n)
            ll    = float(np.log(total).sum())

            if abs(ll - ll_prev) < tol:
                break
            ll_prev = ll

            # M-step
            n_k = resp.sum(axis=1) + 1e-10        # (k,)
            w   = n_k / n
            mu  = (resp * arr).sum(axis=1) / n_k
            sig = np.sqrt((resp * (arr - mu[:, None]) ** 2).sum(axis=1) / n_k)
            sig = np.maximum(sig, arr.std(ddof=1) * 0.01)  # evitar colapso

        if ll > best_ll:
            best_ll  = ll
            best_out = (w.copy(), mu.copy(), sig.copy())

    return (*best_out, best_ll)


class GaussianMixtureAdapter:
    """Adapta el EM de mezcla Gaussiana a la interfaz usada en _CANDIDATES.

    Expone .fit(arr), .logpdf(arr, *params) y .__call__(*params) para que
    ReliabilityService._fit_distribution lo trate igual que sp_stats.norm, etc.

    El vector de params tiene la forma (w1,...,wk, mu1,...,muk, s1,...,sk).
    """

    def __init__(self, k: int):
        self.k = k

    def fit(self, arr: np.ndarray) -> tuple:
        w, mu, sig, _ = _em_gmm(arr, self.k)
        return (*w, *mu, *sig)

    def logpdf(self, arr: np.ndarray, *params) -> np.ndarray:
        return self._frozen(*params).logpdf(arr)

    def __call__(self, *params) -> FrozenGaussianMixture:
        return self._frozen(*params)

    def _frozen(self, *params) -> FrozenGaussianMixture:
        k = self.k
        w   = np.array(params[:k])
        mu  = np.array(params[k:2 * k])
        sig = np.array(params[2 * k:])
        return FrozenGaussianMixture(w, mu, sig)


_CANDIDATES = [
    ("normal",      sp_stats.norm),
    ("t-student",   sp_stats.t),
    ("skew-normal", sp_stats.skewnorm),
    ("gamma",       sp_stats.gamma),
    ("gmm-2",       GaussianMixtureAdapter(2)),
    ("gmm-3",       GaussianMixtureAdapter(3)),
]


# ── KDE no paramétrico ────────────────────────────────────────────────────────

class FrozenKDE:
    """Distribución no paramétrica via Kernel Density Estimation.

    Ajusta una curva suave directamente al histograma colocando un kernel
    Gaussiano sobre cada dato y sumándolos — sin asumir ninguna forma
    paramétrica. Usa la regla de Scott para el bandwidth.

    Interfaz compatible con frozen de scipy: .pdf(), .cdf(), .ppf(), .std().
    """

    def __init__(self, arr: np.ndarray):
        self._kde = sp_stats.gaussian_kde(arr, bw_method="scott")
        self.bw   = float(self._kde.factor)   # bandwidth (parametro efectivo)

        # Grid denso para interpolacion rapida de CDF y momentos
        s  = float(arr.std())
        lo = float(arr.min()) - 4 * s
        hi = float(arr.max()) + 4 * s
        self._grid = np.linspace(lo, hi, 512)

        # CDF exacta via integracion analitica del kernel Gaussiano
        self._cdf_vals = np.array([
            self._kde.integrate_box_1d(-np.inf, x) for x in self._grid
        ])
        self._cdf_vals = np.clip(self._cdf_vals, 0.0, 1.0)

        # std: calculado numericamente sobre el grid (incluye el suavizado del kernel)
        pdf_g     = self._kde(self._grid)
        dx        = self._grid[1] - self._grid[0]
        _trap     = np.trapezoid if hasattr(np, "trapezoid") else np.trapz
        mu        = float(_trap(self._grid * pdf_g, dx=dx))
        ex2       = float(_trap(self._grid ** 2 * pdf_g, dx=dx))
        self._std = float(np.sqrt(max(ex2 - mu ** 2, 0.0)))

    def pdf(self, x) -> np.ndarray:
        return self._kde(np.asarray(x, dtype=float))

    def logpdf(self, x) -> np.ndarray:
        return np.log(np.maximum(self.pdf(x), 1e-300))

    def cdf(self, x: float) -> float:
        return float(np.interp(float(x), self._grid, self._cdf_vals))

    def ppf(self, q: float) -> float:
        return float(np.interp(float(q), self._cdf_vals, self._grid))

    def std(self) -> float:
        return self._std


class ModelLevel(str, Enum):
    PARAMETRIC = "parametric"   # < 24 meses: asume distribucion normal
    EMPIRICAL  = "empirical"    # >= 24 meses: ajusta la mejor distribucion


@dataclass
class DistributionFit:
    name:   str
    params: tuple
    aic:    float
    frozen: object   # scipy.stats frozen distribution


@dataclass
class ReliabilityReport:
    # Serie
    n_months:           int
    series:             list[float]

    # Estadisticas descriptivas
    mean:               float   # media muestral
    variance:           float   # varianza muestral (ddof=1)
    std_dev:            float   # desvio estandar muestral (ddof=1)
    cv:                 float   # coeficiente de variacion = std/|mean| (adimensional)
    pct_positive:       float   # % de meses con ahorro > 0

    # Intervalo de confianza 95% para la media (t de Student, ddof=n-1)
    ci_lower:           float
    ci_upper:           float

    # Modelo
    model_level:        ModelLevel
    distribution_name:  str
    months_to_upgrade:  int
    _fit: DistributionFit = field(repr=False)

    # ------------------------------------------------------------------
    # Escala efectiva
    # ------------------------------------------------------------------

    @property
    def effective_scale(self) -> float:
        """Dispersion real usada por el modelo para calcular probabilidades.

        - Modo PARAMETRICO (normal): coincide con std_dev (ddof=1) porque
          pasamos el std muestral directamente como scale de la normal.
        - Modo EMPIRICO (skewnorm, gamma, t, ...): es fit.frozen.std(),
          el desvio estandar de la distribucion ajustada por MLE.
          No es igual a std_dev ni al parametro 'scale' interno de scipy
          (que en skewnorm puede ser un numero muy grande sin sentido
          intuitivo). effective_scale SI es comparable entre modelos.
        """
        return float(self._fit.frozen.std())

    # ------------------------------------------------------------------
    # Probabilidades
    # ------------------------------------------------------------------

    def prob_reaching(self, target: float) -> float:
        """P(ahorro mensual >= target) segun el modelo activo."""
        return float(1 - self._fit.frozen.cdf(target))

    def _prob_range(self, low: float, high: float) -> float:
        """P(low <= ahorro mensual <= high) — uso interno."""
        cdf = self._fit.frozen.cdf
        return float(cdf(high) - cdf(low))

    def prob_around(self, target: float) -> tuple[float, float, float]:
        """P(ahorro ≈ target) con margen automatico de ±1 desvio estandar.

        Devuelve (probabilidad, limite_inferior, limite_superior).
        """
        margin = self.effective_scale
        low    = target - margin
        high   = target + margin
        return self._prob_range(low, high), low, high

    # ------------------------------------------------------------------

    @property
    def stability_label(self) -> str:
        """Categoria verbal del CV con rangos actualizados."""
        if self.cv < 0.30:
            return "Muy estable"
        if self.cv < 0.60:
            return "Moderado"
        if self.cv < 1.00:
            return "Inestable"
        return "Muy inestable"

    @property
    def _confidence_message(self) -> tuple[str, str]:
        """(titulo, detalle) segun si el IC 95% es positivo, mixto o negativo."""
        if self.ci_lower > 0:
            return (
                "Ahorro confirmado con 95% de confianza",
                f"entre ${self.ci_lower:,.0f} y ${self.ci_upper:,.0f} por mes",
            )
        if self.ci_upper <= 0:
            return (
                "Estas gastando mas de lo que ganas",
                f"IC: ${self.ci_lower:,.0f} a ${self.ci_upper:,.0f} (ambos negativos)",
            )
        return (
            "No hay suficiente evidencia aun",
            f"IC: ${self.ci_lower:,.0f} a ${self.ci_upper:,.0f} (cruza cero)",
        )

    # ------------------------------------------------------------------
    # Presentacion al usuario — formato tabla
    # ------------------------------------------------------------------

    _C1 = 22   # ancho columna izquierda (etiqueta)
    _C2 = 44   # ancho columna derecha  (valor)

    @classmethod
    def _tsep(cls) -> str:
        return "+" + "-" * (cls._C1 + 2) + "+" + "-" * (cls._C2 + 2) + "+"

    @classmethod
    def _trow(cls, label: str, value: str) -> str:
        return f"| {label:<{cls._C1}} | {value:<{cls._C2}} |"

    def print_report(self, targets: list[float], period: str = "") -> None:
        """Tabla unificada: resumen de confiabilidad + probabilidades."""
        BAR = 18
        # columna derecha: "$120,000  100.0%  " + bar = 10+8+2+BAR = 38 → cabe en C2=44
        conf_title, conf_detail = self._confidence_message
        sep = self._tsep()

        header = "Resumen de confiabilidad"
        if period:
            header += f"  |  {period}"

        def prob_row(t: float) -> str:
            p      = self.prob_reaching(t)
            filled = int(p * BAR)
            bar    = "█" * filled + "░" * (BAR - filled)
            nivel  = "Alta" if p >= 0.75 else ("Mod." if p >= 0.40 else "Baja")
            return f"${t:>10,.0f}   {p*100:>5.1f}%   {bar}  {nivel}"

        print()
        print(f"  {header}")
        print(sep)
        print(self._trow("Promedio mensual",     f"${self.mean:,.0f}"))
        print(self._trow("Oscilacion",           f"+/-${self.std_dev:,.0f} sobre el promedio"))
        print(self._trow("Estabilidad",          f"{self.stability_label}  (CV {self.cv:.0%})"))
        print(self._trow("Meses con ahorro > 0", f"{self.pct_positive:.0f}%"))
        print(sep)
        print(self._trow("Confianza 95%", conf_title))
        print(self._trow("",             conf_detail))
        print(sep)
        print(self._trow("Probabilidades", f"{'Objetivo':>10}   {'Prob.':>5}   {'Barra':<{BAR}}"))
        for t in targets:
            print(self._trow("", prob_row(t)))
        print(sep)
        if self.months_to_upgrade > 0:
            print(f"  Faltan {self.months_to_upgrade} meses para que el modelo mejore")
        else:
            print("  Modelo en nivel optimo — distribucion ajustada a tus datos reales")

    # mantener los metodos individuales para uso programatico
    def print_summary(self, period: str = "") -> None:
        self.print_report([], period)

    def print_probability_table(self, targets: list[float]) -> None:
        self.print_report(targets)


def ask_probability(report: "ReliabilityReport") -> None:
    """Consulta interactiva — el usuario elige el tipo de consulta y un monto.
    En Etapa 5 se reemplaza por st.number_input en Streamlit.
    """
    BAR = 24
    sep = "+" + "-" * 14 + "+" + "-" * 10 + "+" + "-" * (BAR + 2) + "+"

    # Ejemplo introductorio con el promedio del reporte
    ex          = report.mean
    p1          = report.prob_reaching(ex)
    p2, lo, hi  = report.prob_around(ex)

    print()
    print("  Consulta libre  (escribe 'salir' para terminar)")
    print()
    print(f"  Modos disponibles  (margen automatico modo 2: +/-${report.effective_scale:,.0f})")
    print(f"    [1]  Al menos $X        →  P(ahorro >= X)")
    print(f"    [2]  Aproximadamente $X →  P(ahorro ≈ X)")
    print()
    print(f"  Ejemplo con promedio ${ex:,.0f}:")
    print(f"    [1]  P(ahorro >= ${ex:,.0f})                          =  {p1*100:.1f}%")
    print(f"    [2]  P(ahorro entre ${lo:,.0f} y ${hi:,.0f})  =  {p2*100:.1f}%")
    print()

    while True:
        raw_mode = input("  Tipo [1/2]: ").strip()
        if raw_mode.lower() in ("salir", "exit", "q", ""):
            break
        if raw_mode not in ("1", "2"):
            print("  Escribe 1 o 2.")
            continue

        raw = input("  Monto $: ").strip()
        if raw.lower() in ("salir", "exit", "q", ""):
            break
        try:
            target = float(raw.replace(".", "").replace(",", ""))
        except ValueError:
            print("  Ingresa un numero valido (ej: 50000)")
            print()
            continue

        print()
        if raw_mode == "1":
            p      = report.prob_reaching(target)
            header = "Objetivo"
            label  = f"${target:>12,.0f}"
        else:
            p, low, high = report.prob_around(target)
            header = "Aprox."
            label  = f"${target:>12,.0f}"
            print(f"  Probabilidad de ahorrar entre ${low:,.0f} y ${high:,.0f}")

        filled = int(p * BAR)
        bar    = "█" * filled + "░" * (BAR - filled)
        nivel  = "Alta" if p >= 0.75 else ("Moderada" if p >= 0.40 else "Baja")
        print(sep)
        print(f"| {header:>14} | {'Prob.':>8} | {'':^{BAR}} |")
        print(sep)
        print(f"| {label} | {p*100:>7.1f}% | {bar} |  {nivel}")
        print(sep)
        print()


class ReliabilityService:
    def __init__(self, savings_series: list[float]):
        if len(savings_series) < 2:
            raise ValueError("Se necesitan al menos 2 meses de historial.")
        self._arr = np.array(savings_series, dtype=float)

    @property
    def n(self) -> int:
        return len(self._arr)

    @property
    def model_level(self) -> ModelLevel:
        return ModelLevel.EMPIRICAL if self.n >= PARAMETRIC_THRESHOLD else ModelLevel.PARAMETRIC

    @property
    def months_to_upgrade(self) -> int:
        return max(0, PARAMETRIC_THRESHOLD - self.n)

    def compute(self) -> ReliabilityReport:
        mean     = float(np.mean(self._arr))
        variance = float(np.var(self._arr, ddof=1))
        std_dev  = float(np.std(self._arr, ddof=1))

        # CV: adimensional — mide dispersion relativa a la media
        # Si la media es negativa o cero usamos el valor absoluto para que
        # el CV siga siendo positivo e interpretable.
        cv = std_dev / abs(mean) if mean != 0 else float("inf")

        # % meses positivos
        pct_positive = float(np.mean(self._arr > 0) * 100)

        # IC 95% para la media via t de Student (correcto para muestras chicas)
        # t.ppf usa ddof = n-1 automaticamente con loc=mean, scale=sem
        sem = std_dev / np.sqrt(self.n)
        t_crit = sp_stats.t.ppf((1 + CI_LEVEL) / 2, df=self.n - 1)
        ci_lower = mean - t_crit * sem
        ci_upper = mean + t_crit * sem

        # Ajuste de distribucion — usa std_dev (ddof=1) en modo parametrico
        fit = self._fit_distribution(mean, std_dev)

        return ReliabilityReport(
            n_months=self.n,
            series=self._arr.tolist(),
            mean=mean,
            variance=variance,
            std_dev=std_dev,
            cv=cv,
            pct_positive=pct_positive,
            ci_lower=ci_lower,
            ci_upper=ci_upper,
            model_level=self.model_level,
            distribution_name=fit.name,
            months_to_upgrade=self.months_to_upgrade,
            _fit=fit,
        )

    def _fit_distribution(self, mean: float, std_dev: float) -> DistributionFit:
        if self.model_level == ModelLevel.PARAMETRIC:
            # Usa mean y std_dev (ddof=1) calculados arriba — NO re-estima con MLE
            # para evitar la discrepancia entre ddof=0 (MLE) y ddof=1 (muestral)
            frozen = sp_stats.norm(loc=mean, scale=std_dev)
            loglik = float(np.sum(sp_stats.norm.logpdf(self._arr, mean, std_dev)))
            aic    = 2 * 2 - 2 * loglik
            return DistributionFit("normal", (mean, std_dev), aic, frozen)

        # Modo empirico: prueba candidatos parametricos y elige el de menor AIC
        best: DistributionFit | None = None
        for name, dist in _CANDIDATES:
            try:
                params = dist.fit(self._arr)
                loglik = float(np.sum(dist.logpdf(self._arr, *params)))
                k      = len(params)
                aic    = 2 * k - 2 * loglik
                if best is None or aic < best.aic:
                    best = DistributionFit(name, params, aic, dist(*params))
            except Exception:
                continue

        # Candidato no parametrico: KDE (k=1, el bandwidth es el unico parametro libre)
        try:
            kde_frozen = FrozenKDE(self._arr)
            kde_loglik = float(np.sum(kde_frozen.logpdf(self._arr)))
            kde_aic    = 2 * 1 - 2 * kde_loglik
            if best is None or kde_aic < best.aic:
                best = DistributionFit("kde", (kde_frozen.bw,), kde_aic, kde_frozen)
        except Exception:
            pass

        return best


# ──────────────────────────────────────────────────────────────────────────────
# Evolución histórica de σ_pred
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class SigmaPredPoint:
    label:          str          # "Ene 2024"
    n:              int          # meses usados en el cálculo
    sigma_pred:     float | None # None cuando n < 2
    classification: str          # "insuficiente" | "en desarrollo" | "confiable"

    @property
    def status_tag(self) -> str:
        if self.classification == "insuficiente":
            return "(insuficiente)"
        if self.classification == "en desarrollo":
            return "⚠️  en desarrollo"
        return "✅ confiable"


def _classify_n(n: int) -> str:
    if n < 6:
        return "insuficiente"
    if n < 24:
        return "en desarrollo"
    return "confiable"


def sigma_pred_history(
    savings_series: list[float],
    month_labels: list[tuple[int, int]] | None = None,
) -> list[SigmaPredPoint]:
    """Evolución histórica de σ_pred: recalcula mes a mes con datos acumulados.

    Para cada posición i en savings_series, ajusta el modelo de confiabilidad
    usando únicamente los datos savings_series[0:i+1] y extrae el effective_scale
    (desvío estándar de la distribución ajustada).

    Args:
        savings_series: Serie completa de ahorros, de más antiguo a más reciente.
        month_labels:   Lista de (year, month) para etiquetar cada punto.
                        Si es None se usan etiquetas genéricas "Mes 1", "Mes 2", ...

    Returns:
        Lista de SigmaPredPoint en orden cronológico, uno por mes.
    """
    points: list[SigmaPredPoint] = []

    for i, _ in enumerate(savings_series):
        n      = i + 1
        subset = savings_series[:n]

        if month_labels and i < len(month_labels):
            year, month = month_labels[i]
            label = f"{_MONTH_ABBR[month - 1]} {year}"
        else:
            label = f"Mes {n}"

        sigma: float | None = None
        if n >= 2:
            try:
                sigma = ReliabilityService(subset).compute().effective_scale
            except Exception:
                pass

        points.append(SigmaPredPoint(
            label=label,
            n=n,
            sigma_pred=sigma,
            classification=_classify_n(n),
        ))

    return points


def print_sigma_history(points: list[SigmaPredPoint]) -> None:
    """Imprime la tabla de evolución histórica de σ_pred."""
    W_MES = 12
    W_N   = 4
    W_SIG = 13
    sep   = "─" * (W_MES + W_N + W_SIG + 8)

    print()
    print(f"{'Mes':<{W_MES}}  {'n':>{W_N}}  {'σ_pred':>{W_SIG}}")
    print(sep)
    for pt in points:
        if pt.sigma_pred is not None:
            sig = f"$ {pt.sigma_pred:>10,.0f}"
        else:
            sig = f"{'—':>{W_SIG}}"
        print(f"{pt.label:<{W_MES}}  {pt.n:>{W_N}}  {sig}  {pt.status_tag}")
