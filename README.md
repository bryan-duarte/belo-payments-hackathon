<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/kalendium-logo-dark.png">
  <img alt="Kalendium" src="docs/images/kalendium-logo-light.png" width="360">
</picture>

### Tus cuentas, pagadas a tiempo desde Belo.

Un agente financiero que lee tus cartolas y cuentas, arma tu calendario de pagos,<br>
encuentra ofertas y prepara cada pago en Belo, siempre dentro de las reglas que tú defines.

[**Probar Kalendium →**](https://kalendium.bryanjavier.com) &nbsp;·&nbsp; [Arquitectura](#arquitectura) &nbsp;·&nbsp; [Correr en local](#correr-en-local) &nbsp;·&nbsp; [Despliegue](docs/DEPLOY.md)

![Python 3.13](https://img.shields.io/badge/Python-3.13-1f1f1f?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-1f1f1f?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1f1f1f?logo=langchain&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-1f1f1f?logo=nextdotjs&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-1f1f1f?logo=postgresql&logoColor=white)
![Belo MCP](https://img.shields.io/badge/Belo-MCP-594ff4)

<br>

<img alt="Landing de Kalendium" src="docs/images/screens/01-landing.png" width="100%">

</div>

---

## ¿Qué es Kalendium?

Kalendium es el MVP que construimos para la **Belo Payments Hackathon**. El nombre viene de las *Kalendae* romanas, el primer día de cada mes, cuando vencían las deudas (y de donde viene la palabra "calendario").

La idea es simple: tus cuentas llegan por correo o por WhatsApp, tus cartolas cuentan cómo gastas, y tu dinero vive en Belo. Kalendium une esas tres piezas:

1. **Entiende tu historia financiera.** Busca tus cartolas en Gmail (o las subes tú), las desencripta, extrae cada movimiento y aprende de ellas.
2. **Planifica.** Arma un calendario con vencimientos, cobros automáticos, pagos programados y ofertas vigentes.
3. **Actúa con permiso.** Cuando llega una cuenta, un agente la revisa, la compara con tus reglas y prepara la orden de pago en Belo. Lo que supera tus límites espera tu aprobación.

> **¿Eres jurado?** En [kalendium.bryanjavier.com](https://kalendium.bryanjavier.com) usa el botón **"Probar con datos de demostración"**. Crea una cuenta aislada con Gmail, WhatsApp y Belo simulados, pero el pipeline real (extracción, memorias, calendario y agente) corre sobre los datos de prueba. No necesitas conectar ninguna cuenta real.

## Funcionalidades

### Onboarding en minutos

<table>
  <tr>
    <td width="50%"><img alt="Selector de países y bancos" src="docs/images/screens/03-onboarding-banks.png"></td>
    <td width="50%"><img alt="Análisis y plan al final del onboarding" src="docs/images/screens/04-onboarding-analysis.png"></td>
  </tr>
</table>

- **Multi país y multi banco.** Selector con bancos, tarjetas y billeteras digitales de más de 20 países, con Chile primero. Las cartolas pueden venir de hasta **5 bancos**, con un máximo de **24 archivos**.
- **Búsqueda de cartolas en Gmail.** Vía Composio, busca estados de cuenta de los últimos **12 meses** sin importar el banco, y descarga los PDF adjuntos.
- **Pistas de contraseña.** Muchos bancos protegen sus PDF con clave. Kalendium lee el correo del banco y te muestra la pista (por ejemplo, "los primeros dígitos de tu RUT") antes de pedírtela.
- **Narrador en vivo.** Un agente narra cada paso mientras procesa: cartolas encontradas, movimientos extraídos, cosas aprendidas y el plan del mes.

### Calendario financiero

<table>
  <tr>
    <td width="62%"><img alt="Día seleccionado con el panel lateral" src="docs/images/screens/06-calendar-day.png"></td>
    <td width="38%"><img alt="Calendario en el teléfono" src="docs/images/screens/16-calendar-phone.png"></td>
  </tr>
</table>

Vista mensual amplia con panel por día y seis tipos de entrada: **Te necesita**, **Vence**, **Pago programado**, **Cobro automático**, **Oferta** (marcada como *Vigente*) y **Revisión del agente**. Un despachador toma las entradas que vencen y las ejecuta como corridas del agente, con unos días de margen antes de cada vencimiento.

### Bandeja y agentes

<table>
  <tr>
    <td width="50%"><img alt="Bandeja con hilos del agente" src="docs/images/screens/07-bandeja.png"></td>
    <td width="50%"><img alt="Bandeja filtrada por Con ofertas" src="docs/images/screens/08-bandeja-ofertas.png"></td>
  </tr>
</table>

- **Bandeja.** Cada cuenta, sugerencia o investigación es un hilo. Puedes pedirle cosas al agente en lenguaje natural ("Paga la cuenta de la luz") y seguir la corrida en vivo.
- **Ingreso de cuentas.** Llegan por Gmail o por WhatsApp. El agente identifica el comercio, el monto y el vencimiento, y prepara la orden de pago en Belo.
- **Agentes programados.** Un asesor diario detecta cobros duplicados, cargos no reconocidos, suscripciones y próximos vencimientos. Las investigaciones de descuentos buscan en la web (Tavily) y los resultados con promociones quedan en el filtro **Con ofertas**.
- **Aprobaciones y reglas.** Montos máximos, comercios y monedas que se aprueban solos; todo lo demás espera tu visto bueno, con las señales de riesgo a la vista.

<img alt="Reglas del agente: límites por moneda, por contraparte y puntaje de riesgo" src="docs/images/screens/12-reglas.png" width="100%">

### Memoria y datos

<table>
  <tr>
    <td width="50%"><img alt="Memoria financiera" src="docs/images/screens/09-memoria.png"></td>
    <td width="50%"><img alt="Movimientos" src="docs/images/screens/10-movimientos.png"></td>
  </tr>
</table>

- **Memorias financieras.** Ingresos, gastos fijos, suscripciones, comercios habituales y eventos, extraídos de tus cartolas con búsqueda semántica (pgvector). Puedes editarlas, apagarlas o borrarlas.
- **Movimientos y Cartolas.** Un solo libro de movimientos para todas las fuentes (cartolas de Gmail, subidas, WhatsApp y Belo). Cada cartola se puede abrir y ver su PDF original. Todos los agentes pueden consultar este historial.

<img alt="Cartolas agrupadas por banco" src="docs/images/screens/11-cartolas.png" width="100%">

### Conexiones

<table>
  <tr>
    <td width="50%"><img alt="WhatsApp con Kapso" src="docs/images/screens/13-whatsapp.png"></td>
    <td width="50%"><img alt="Cuenta Belo conectada por MCP" src="docs/images/screens/14-cuenta-belo.png"></td>
  </tr>
</table>

- **Belo MCP.** Cada usuario conecta su cuenta Belo por OAuth. Los tokens se guardan cifrados y los permisos de escritura solo se piden si el usuario marca "Operar".
- **WhatsApp (Powered by Kapso).** Conecta con un código de activación al número de Kalendium o usa **"Conectar mi número"**. Reenvía una boleta en PDF o foto y el agente se encarga.
- **Webhooks y Slack.** Envía eventos firmados (pagos pendientes, ejecutados, bloqueados, sugerencias, corridas) a cualquier URL, con formato nativo para Slack y registro de entregas.

### Modo demo

<table>
  <tr>
    <td width="50%"><img alt="Login con el botón de datos de demostración" src="docs/images/screens/02-login-demo.png"></td>
    <td width="50%"><img alt="Panel Modo demo sobre el calendario" src="docs/images/screens/15-modo-demo-panel.png"></td>
  </tr>
</table>

El botón **"Probar con datos de demostración"** del login crea una cuenta nueva y aislada para una persona ficticia, con cartolas de BCI, CMR y Banco Falabella de seis meses. Durante la demo, el panel flotante **Modo demo** dispara eventos reales: llega una cuenta por Gmail, una boleta por WhatsApp o un análisis del asesor, y todo corre por el mismo pipeline que una cuenta real.

## Arquitectura

```mermaid
flowchart LR
    subgraph Canales
        GM[Gmail<br/>Composio]
        WA[WhatsApp<br/>Kapso]
    end

    subgraph Frontend["Frontend · Next.js 16 (Vercel)"]
        UI[Landing, login,<br/>onboarding y consola]
    end

    subgraph Backend["Backend · FastAPI (un proceso)"]
        API[API REST + SSE]
        AG[Agente LangGraph<br/>Claude]
        LOOPS[Bucles: calendario,<br/>asesor diario, webhooks,<br/>relay de auditoría]
        PIPE[Pipeline de cartolas<br/>PDF → movimientos → memorias]
    end

    subgraph Datos["PostgreSQL 17"]
        P[(belo_product)]
        A[(belo_agent<br/>pgvector + checkpointer)]
        AU[(belo_audit<br/>pgaudit)]
    end

    BELO[Belo MCP<br/>OAuth]
    OUT[Slack / webhooks]

    UI <--> API
    GM -- webhook --> API
    WA -- webhook --> API
    API --> AG & PIPE
    LOOPS --> AG
    AG -- herramientas MCP --> BELO
    AG --> P & A
    PIPE --> P & A
    API --> AU
    LOOPS --> OUT
```

| Capa | Tecnología | Qué hace |
|---|---|---|
| Frontend | Next.js 16, React 19, Tailwind 4, Poppins | Landing, login (correo, apodo o demo), onboarding y consola. Todo en español de Chile. |
| API | FastAPI, Python 3.13, `uv` | REST + Server-Sent Events para corridas y eventos en vivo. |
| Agente | LangGraph + Claude (Anthropic) | Paga cuentas, investiga ofertas y responde en la bandeja con herramientas de Belo MCP, historial y perfil. |
| Decisiones | OpenAI | Guardrails de entrada, juez de memoria y clasificadores (cartolas, cuentas, correo, calendario). |
| `belo_product` | PostgreSQL 17 | Usuarios, cartolas, movimientos, calendario, reglas, bandeja y webhooks. |
| `belo_agent` | PostgreSQL 17 + pgvector | Memorias con embeddings y el checkpointer de LangGraph. |
| `belo_audit` | PostgreSQL 17 + pgaudit | Registro de auditoría encadenado de cada acción, con su propio rol. |
| Integraciones | Composio, Kapso, Belo MCP, Tavily | Gmail, WhatsApp, pagos y búsqueda web. |

El backend es un monolito modular. Cada carpeta de `backend/modules` es independiente y solo se comunica con las demás a través de `backend/clients`; la API nunca toca el interior de un módulo. Estas reglas las verifica `import-linter` en cada `check`.

```
.
├── backend/            FastAPI, módulos, migraciones Alembic (una por base) y tests
│   ├── api/            routers HTTP
│   ├── clients/        interfaces entre módulos
│   ├── contracts/      DTOs compartidos
│   ├── core/           config, bases de datos, cifrado, logs
│   └── modules/        agent, onboarding, statements, calendar, inbox, advisor,
│                       financial_memory, policy, webhooks, demo_mode, ...
├── frontend/           Next.js (app router): landing, onboarding y consola
├── infra/              imágenes de Postgres (pgvector + pgaudit)
├── docs/               despliegue, planes, evidencia e imágenes
└── docker-compose.yml  las tres bases para desarrollo
```

## Correr en local

**Requisitos:** Docker, Python 3.13 con [`uv`](https://docs.astral.sh/uv/), Node 20+ y pnpm.

```bash
# 1. Variables de entorno
cp .env.example .env                       # completa las claves <your-...>
cp frontend/.env.example frontend/.env.local

# 2. Bases de datos (product :5432, agent :5434, audit :5436)
docker compose up -d

# 3. Backend: crea las bases y el rol de auditoría, migra y levanta la API en :8000
cd backend
uv sync
uv run python -m core.db.bootstrap
uv run alembic -n product upgrade head
uv run alembic -n agent upgrade head
uv run alembic -n audit upgrade head
uv run uvicorn api.app:app --reload --port 8000

# 4. Frontend en :3000 (otra terminal)
cd frontend
pnpm install
pnpm dev
```

Abre <http://localhost:3000/login> y entra con **"Probar con datos de demostración"**.

### Claves

| Variable | Para qué | ¿Obligatoria? |
|---|---|---|
| `BELO_LLM__ANTHROPIC_API_KEY` | Agente, asesor y narrador | Sí, la API no parte sin ella |
| `BELO_GUARDRAILS__OPENAI_API_KEY` | Guardrails, memoria y clasificadores | Recomendada; sin ella se apagan memoria y clasificadores |
| `BELO_COMPOSIO__*` | Gmail real (búsqueda de cartolas y cuentas nuevas) | Solo para cuentas reales |
| `BELO_KAPSO__*` | WhatsApp real | Solo para cuentas reales |
| `BELO_TAVILY__API_KEY` | Investigación de ofertas en la web | Opcional |
| `BELO_DEMO__MODE_ENABLED` | Botón de datos de demostración | `true` por defecto |

La lista completa, con valores por defecto y comentarios, está en [`.env.example`](.env.example). La fuente de verdad es `backend/core/config.py`.

### Calidad

```bash
cd backend && uv run pytest -q        # tests
pnpm check                            # ruff, import-linter y biome en todo el monorepo
```

## Despliegue

Producción vive en **[kalendium.bryanjavier.com](https://kalendium.bryanjavier.com)**: el frontend en Vercel y el backend más Postgres (pgvector + pgaudit) en Railway. El backend corre como un solo proceso de larga vida, porque mantiene bucles en segundo plano, `LISTEN/NOTIFY` y streams SSE. La guía paso a paso está en [docs/DEPLOY.md](docs/DEPLOY.md).

## Seguridad y privacidad

- Ningún pago sale sin pasar por tus reglas; lo que las excede espera tu aprobación.
- Tokens de Belo y claves de cartolas cifrados en reposo (Fernet).
- Guardrails sobre todo lo que entra al agente: correos, boletas y mensajes.
- Auditoría en una base separada, con su propio rol y pgaudit.
- Los webhooks salientes van firmados con HMAC y solo a URLs públicas `https`.

## Diseño

La interfaz sigue el sistema de [DESIGN.md](DESIGN.md): superficies blancas, un solo color de acción (violeta `#594ff4`), controles tipo píldora y Poppins para títulos. El logo es una matriz de puntos de 5×5 que dibuja una **K**, con un punto violeta que marca "hoy".

---

<div align="center">
<sub>Hecho para la Belo Payments Hackathon · 2026</sub>
</div>
