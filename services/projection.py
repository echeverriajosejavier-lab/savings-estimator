"""Proyeccion futura: tendencia lineal + simulacion Monte Carlo."""
from dataclasses import dataclass, field
from datetime import date
import numpy as np
from scipy import stats as sp_stats

N_SIMULATIONS = 1_000


@dataclass
class TrendQuality:
    sigma_res: float   # desvio estandar de los residuos
    n:         int     # cantidad de meses de historial
    ss_x:      float   # suma de cuadrados de x (para calculo de sigma_pred)
    slope:     float
    se_slope:  float

    def sigma_pred(self, k: int) -> float:
        """σ del intervalo de prediccion para el k-esimo mes proyectado (k=1,2,...)."""
        x_bar  = (self.n - 1) / 2.0
        x_proj = (self.n - 1) + k
        return self.sigma_res * np.sqrt(1 + 1 / self.n + (x_proj - x_bar) ** 2 / self.ss_x)

    @property
    def label(self) -> str:
        if self.n >= 24:
            return "Incertidumbre controlada"
        if self.n >= 12:
            return "Incertidumbre moderada"
        return "Incertidumbre alta"

    @property
    def message(self) -> str:
        if self.n >= 24:
            return f"Con {self.n} meses de historial, las bandas de prediccion crecen lentamente."
        if self.n >= 12:
            return f"Con {self.n} meses, las bandas se abren a ritmo moderado al alejarse del historial."
        return f"Con solo {self.n} meses, las bandas crecen rapido. Mas historial reducira la incertidumbre."

    @property
    def icon(self) -> str:
        if self.n >= 24:
            return "OK"
        if self.n >= 12:
            return "~~"
        return "!!"


@dataclass
class ProjectionResult:
    points:  list["ProjectionPoint"]
    quality: TrendQuality

    @property
    def historical(self) -> list["ProjectionPoint"]:
        return [p for p in self.points if p.is_historical]

    @property
    def projected(self) -> list["ProjectionPoint"]:
        return [p for p in self.points if not p.is_historical]


@dataclass
class ProjectionPoint:
    year:          int
    month:         int
    is_historical: bool
    actual:        float | None   # valor real (solo puntos historicos)
    trend:         float          # tendencia lineal (historial y proyeccion)
    sigma_pred:    float | None   # σ del intervalo de prediccion (solo proyectados)
    p10:           float | None   # percentil 10 — banda pesimista
    p50:           float | None   # mediana Monte Carlo
    p90:           float | None   # percentil 90 — banda optimista

    @property
    def date(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def label(self) -> str:
        months = ["Ene","Feb","Mar","Abr","May","Jun",
                  "Jul","Ago","Sep","Oct","Nov","Dic"]
        return f"{months[self.month - 1]} {self.year}"


@dataclass
class CumulativeResult:
    horizon:     int
    trend_total: float                        # suma deterministica de tendencias
    _sims:       np.ndarray = field(repr=False)  # ahorro acumulado por simulacion

    def at_confidence(self, confidence: float) -> float:
        """Ahorro acumulado garantizado con esa probabilidad.

        P(acumulado >= retorno) = confidence
        confidence=0.90 → percentil 10 (escenario pesimista confiable)
        confidence=0.10 → percentil 90 (escenario optimista poco probable)
        """
        return float(np.percentile(self._sims, (1.0 - confidence) * 100.0))

    def print_table(self) -> None:
        LEVELS = [
            (0.90, ""),
            (0.75, ""),
            (0.50, "  <- escenario base"),
            (0.25, ""),
            (0.10, ""),
        ]
        print()
        print(f"  ¿Cuanto ahorrarias en {self.horizon} meses?")
        print("  " + "─" * 47)
        for conf, note in LEVELS:
            val = self.at_confidence(conf)
            print(f"  Con {conf:.0%} de confianza:  al menos ${val:>12,.0f}{note}")
        print()


class ProjectionService:
    def __init__(
        self,
        savings_series: list[float],
        start_year:  int,
        start_month: int,
    ):
        """
        savings_series : historial de ahorros (mas antiguo primero)
        start_year/month: anio y mes del PRIMER punto del historial
        """
        if len(savings_series) < 2:
            raise ValueError("Se necesitan al menos 2 meses para proyectar.")
        self._series      = np.array(savings_series, dtype=float)
        self._n           = len(self._series)
        self._start_year  = start_year
        self._start_month = start_month

    # ------------------------------------------------------------------
    # Proyeccion principal
    # ------------------------------------------------------------------

    def project(
        self,
        horizon: int,
        n_sims:  int = N_SIMULATIONS,
    ) -> ProjectionResult:
        """Devuelve historial real + `horizon` meses proyectados."""
        intercept, slope, quality = self._fit_regression()
        n = self._n

        def trend_at(t: float) -> float:
            return float(intercept + slope * t)

        points: list[ProjectionPoint] = []

        # Puntos historicos
        for i in range(n):
            yr, mo = self._month_offset(i)
            points.append(ProjectionPoint(
                year=yr, month=mo,
                is_historical=True,
                actual=float(self._series[i]),
                trend=trend_at(i),
                sigma_pred=None,
                p10=None, p50=None, p90=None,
            ))

        # Puntos proyectados con Monte Carlo
        for k in range(1, horizon + 1):
            t       = float(n - 1 + k)
            yr, mo  = self._month_offset(n - 1 + k)
            base    = trend_at(t)
            sigma_k = quality.sigma_pred(k)

            # Ruido proporcional a sigma_pred(k): incertidumbre crece con la distancia al historial
            sims = base + np.random.normal(0, sigma_k, n_sims)

            points.append(ProjectionPoint(
                year=yr, month=mo,
                is_historical=False,
                actual=None,
                trend=base,
                sigma_pred=sigma_k,
                p10=float(np.percentile(sims, 10)),
                p50=float(np.percentile(sims, 50)),
                p90=float(np.percentile(sims, 90)),
            ))

        return ProjectionResult(points=points, quality=quality)

    # ------------------------------------------------------------------
    # Ahorro acumulado
    # ------------------------------------------------------------------

    def project_cumulative(
        self,
        horizon: int,
        n_sims:  int = N_SIMULATIONS,
    ) -> CumulativeResult:
        """Distribucion del ahorro acumulado a lo largo de `horizon` meses.

        Cada simulacion suma `horizon` valores mensuales independientes, cada
        uno con ruido Normal(0, sigma_pred(k)).  El resultado es la distribucion
        del total acumulado, no de un mes puntual.
        """
        intercept, slope, quality = self._fit_regression()
        n = self._n

        trend_total     = 0.0
        cumulative_sims = np.zeros(n_sims)

        for k in range(1, horizon + 1):
            t_k     = float(n - 1 + k)
            trend_k = float(intercept + slope * t_k)
            sigma_k = quality.sigma_pred(k)

            trend_total     += trend_k
            cumulative_sims += trend_k + np.random.normal(0, sigma_k, n_sims)

        return CumulativeResult(
            horizon=horizon,
            trend_total=trend_total,
            _sims=cumulative_sims,
        )

    # ------------------------------------------------------------------
    # Internos
    # ------------------------------------------------------------------

    def _fit_regression(self) -> tuple[float, float, TrendQuality]:
        """Regresion lineal sobre la serie historica. Devuelve (intercept, slope, quality)."""
        n = self._n
        x = np.arange(n, dtype=float)

        x_bar = float(x.mean())
        ss_x  = float(np.sum((x - x_bar) ** 2))

        slope, intercept, _, _, se_slope = sp_stats.linregress(x, self._series)

        residuals = self._series - (intercept + slope * x)
        std_res   = float(np.std(residuals, ddof=1))

        quality = TrendQuality(
            sigma_res=std_res,
            n=n,
            ss_x=ss_x,
            slope=float(slope),
            se_slope=float(se_slope),
        )
        return float(intercept), float(slope), quality

    def _month_offset(self, offset: int) -> tuple[int, int]:
        total = (self._start_month - 1) + offset
        return self._start_year + total // 12, (total % 12) + 1


# ── Consulta interactiva ───────────────────────────────────────────────

def ask_cumulative(service: ProjectionService) -> None:
    """Consulta interactiva de ahorro acumulado en terminal."""
    print()
    print("  Consulta de ahorro acumulado  (escribe 'salir' para terminar)")
    print()

    while True:
        raw = input("  Horizonte en meses: ").strip()
        if raw.lower() in ("salir", "exit", "q", ""):
            break
        try:
            horizon = int(raw)
            if horizon < 1:
                raise ValueError
        except ValueError:
            print("  Ingresa un numero entero positivo.")
            continue

        result = service.project_cumulative(horizon)

        raw2 = input("  Confianza % especifica (Enter = tabla completa): ").strip()
        if raw2.lower() in ("salir", "exit", "q"):
            break

        if raw2 == "":
            result.print_table()
            continue

        try:
            conf = float(raw2) / 100.0
            if not (0.0 < conf < 1.0):
                raise ValueError
        except ValueError:
            print("  Ingresa un numero entre 1 y 99.")
            continue

        val = result.at_confidence(conf)
        print(f"\n  Con {conf:.0%} de confianza ahorrarias al menos ${val:,.0f} en {horizon} meses.\n")
