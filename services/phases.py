"""Deteccion automatica de fases de variabilidad en la serie de ahorros."""
from dataclasses import dataclass
import numpy as np


@dataclass
class VariabilityPhase:
    start_idx: int    # indice inclusivo de inicio en la serie
    end_idx:   int    # indice exclusivo de fin
    n:         int    # cantidad de meses
    std_dev:   float  # desvio estandar dentro de la fase (ddof=1)
    label:     str    # "alta" | "baja"


def _seg_cost(arr: np.ndarray, i: int, j: int) -> float:
    """N * log(var_MLE) para el segmento arr[i:j].

    Usar ddof=0 (MLE) es correcto aqui porque maximizamos la verosimilitud,
    no estimamos la varianza poblacional.
    """
    n = j - i
    if n < 2:
        return np.inf
    var = float(np.var(arr[i:j], ddof=0))
    return n * np.log(max(var, 1.0))   # piso en 1 para evitar -inf con serie constante


def _optimal_split(
    arr: np.ndarray,
    k: int,
    min_len: int,
) -> tuple[list[int], float]:
    """Programacion dinamica: k-1 cortes optimos que minimizan el costo total.

    Returns:
        breakpoints : indices de inicio de cada segmento excepto el primero
        total_cost  : suma de costos de los k segmentos
    """
    n = len(arr)
    INF = 1e18

    # dp[j][s] = minimo costo de segmentar arr[:j] en s segmentos
    dp   = np.full((n + 1, k + 1), INF)
    prev = np.full((n + 1, k + 1), -1, dtype=int)
    dp[0][0] = 0.0

    for j in range(min_len, n + 1):
        for s in range(1, min(k, j // min_len) + 1):
            for i in range((s - 1) * min_len, j - min_len + 1):
                if dp[i][s - 1] < INF:
                    c = dp[i][s - 1] + _seg_cost(arr, i, j)
                    if c < dp[j][s]:
                        dp[j][s] = c
                        prev[j][s] = i

    # Reconstruir breakpoints retrocediendo por la tabla
    bps: list[int] = []
    j, s = n, k
    while s > 1:
        i = prev[j][s]
        bps.append(i)
        j, s = i, s - 1
    bps.reverse()
    return bps, float(dp[n][k])


def detect_phases(
    savings_series: list[float],
    min_phase: int = 6,
    max_phases: int = 5,
) -> list[VariabilityPhase]:
    """Detecta fases de variabilidad alta/baja en la serie de ahorros.

    Algoritmo:
    1. Para cada k en [1, max_phases], encuentra los k-1 puntos de corte
       optimos que minimizan la suma de varianzas dentro de cada segmento.
    2. Elige el k que minimiza BIC = costo_total + k * log(n).
    3. Clasifica cada fase como 'alta' o 'baja' relativa a la mediana de
       desvios de todas las fases detectadas.

    Args:
        savings_series: serie de ahorros, de mas antiguo a mas reciente.
        min_phase:      minimo de meses por fase (evita segmentos diminutos).
        max_phases:     maximo de fases a evaluar.

    Returns:
        Lista de VariabilityPhase en orden cronologico.
    """
    arr = np.array(savings_series, dtype=float)
    n   = len(arr)

    best_bic  = np.inf
    best_bps: list[int] = []

    for k in range(1, max_phases + 1):
        if k * min_phase > n:
            break
        bps, ll_cost = _optimal_split(arr, k, min_phase)
        bic = ll_cost + k * np.log(n)
        if bic < best_bic:
            best_bic = bic
            best_bps = bps

    edges = [0] + best_bps + [n]
    phases: list[VariabilityPhase] = []
    for i in range(len(edges) - 1):
        s, e = edges[i], edges[i + 1]
        seg  = arr[s:e]
        std  = float(np.std(seg, ddof=1)) if len(seg) > 1 else 0.0
        phases.append(VariabilityPhase(start_idx=s, end_idx=e, n=e - s, std_dev=std, label=""))

    # Clasificar relativo al punto medio entre el desvio mas bajo y el mas alto.
    # Usar el punto medio (no la mediana) evita la ambiguedad cuando una fase
    # tiene exactamente el valor mediano en conjuntos de k impar.
    stds = [p.std_dev for p in phases]
    threshold = (min(stds) + max(stds)) / 2.0
    for p in phases:
        p.label = "alta" if p.std_dev > threshold else "baja"

    return phases
