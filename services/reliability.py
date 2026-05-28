"""Metricas de confiabilidad sobre la serie de ahorros mensuales."""
from dataclasses import dataclass, field
from enum import Enum
import numpy as np
from scipy import stats as sp_stats

PARAMETRIC_THRESHOLD = 24
CI_LEVEL = 0.95

_CANDIDATES = [
    ("normal",      sp_stats.norm),
    ("t-student",   sp_stats.t),
    ("skew-normal", sp_stats.skewnorm),
    ("gamma",       sp_stats.gamma),
]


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

        # Modo empirico: prueba candidatos y elige el de menor AIC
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
        return best
