# Savings Estimator

Herramienta de análisis y proyección de capacidad de ahorro diseñada para ingresos variables. Calcula métricas de confiabilidad y simula escenarios futuros usando estadística aplicada.

## Descripción

El problema con los ingresos variables es que el ahorro fluctúa mes a mes, lo que hace difícil estimar cuánto se puede ahorrar de forma sostenida. Esta herramienta resuelve eso calculando métricas de estabilidad sobre el historial y proyectando el ahorro futuro con intervalos de confianza.

## Funcionalidades

- **Registro de ingresos y gastos** por mes, distinguiendo gastos fijos (recurrentes) de gastos adicionales (puntuales)
- **Historial de ahorro** mensual y acumulado con seguimiento de balance
- **Métricas de confiabilidad**: coeficiente de variación, porcentaje de meses positivos, intervalo de confianza al 95%
- **Proyecciones**: tendencia lineal + simulación Monte Carlo para estimar ahorro futuro con incertidumbre
- **Monitor de alertas**: detecta meses con ahorro negativo o por debajo del umbral definido

## Stack técnico

| Capa | Tecnología |
|------|-----------|
| Base de datos | PostgreSQL |
| ORM | SQLAlchemy 2.x |
| Migraciones | Alembic |
| Análisis estadístico | NumPy, SciPy |
| Configuración | python-dotenv |

## Arquitectura

```
savings_estimator/
├── db/
│   ├── models/          # Modelos SQLAlchemy (Month, Income, Expense, Balance)
│   └── connection.py    # Sesión de base de datos
├── services/
│   ├── savings.py       # Cálculo de ahorro mensual
│   ├── balance.py       # Balance acumulado
│   ├── reliability.py   # Métricas estadísticas de confiabilidad
│   ├── projection.py    # Proyección lineal + Monte Carlo
│   └── monitor.py       # Alertas y monitoreo
├── alembic/             # Migraciones de base de datos
└── demo_*.py            # Scripts de demostración por etapa
```

## Instalación

**Requisitos:** Python 3.10+, PostgreSQL

```bash
# Clonar el repositorio
git clone https://github.com/echeverriajosejavier/savings-estimator.git
cd savings-estimator

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tu DATABASE_URL

# Ejecutar migraciones
alembic upgrade head

# Cargar datos de ejemplo
python seed.py
```

## Demos

Cada script de demo muestra una capa del sistema de forma aislada:

```bash
python demo_stage2.py    # Historial de ahorro
python demo_stage3.py    # Métricas de confiabilidad
python demo_stage4.py    # Proyección y Monte Carlo
python demo_monitor.py   # Sistema de alertas
python demo_graficos.py  # Visualización de resultados
```

## Configuración

Copia `.env.example` a `.env` y completa:

```
DATABASE_URL=postgresql://usuario:contraseña@localhost:5432/savings_db
```
