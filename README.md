# Rateplan

[![CI](https://github.com/ZoniD/rateplan/actions/workflows/ci.yml/badge.svg)](https://github.com/ZoniD/rateplan/actions/workflows/ci.yml)

Rateplaner for rådgiverhonorarer – fra honorar til fakturakladde i e-conomic.

Eksamensprojekt, Python Elective, EK, efterår 2026.

## Problemet

Rådgiverhonorarer på byggeprojekter faktureres som månedlige rater over flere år. I dag laves
rateplanen i et Excel-ark pr. projekt, og hver rate tastes manuelt ind i e-conomic. Det giver
beløb, der ikke er afrundet til øre, intet samlet overblik og dobbeltarbejde.

| Værktøj   | Hvad det kan                   | Hvorfor det ikke er nok                                         |
| --------- | ------------------------------ | --------------------------------------------------------------- |
| Timelog   | Tidsregistrering, fakturering  | Rateplaner på fastprisprojekter laves stadig i Excel            |
| Excel     | Alt kan beregnes               | Ingen øre-afrunding, ingen validering, intet overblik           |
| e-conomic | Fakturering og bogføring       | Ved intet om faser, rater og honorarfordeling                   |

## Løsningen

1. Beregner en **øre-præcis rateplan** ud fra faser, fordelingsydelser og underrådgivere.
2. Viser på tværs af alle projekter, **hvad der skal faktureres** i en given måned.
3. Opretter **fakturakladden i e-conomic** og gemmer fakturanummeret.

## Kom i gang

Opret først en `.env`-fil og udfyld `API_KEY` (se kommentaren i filen):

```bash
git clone https://github.com/ZoniD/rateplan.git
cd rateplan
cp .env.example .env
```

### Med Docker (anbefalet)

```bash
docker compose up --build -d
docker compose exec api rateplan create-user deb                          # vælg et kodeord
docker compose exec api rateplan import examples/eksempelprojekt.json     # demo-data
```

Åbn <http://localhost:8501> og log ind. Stop med `docker compose down` – data bevares i `data/`.

### Med uv (uden Docker)

Kræver [uv](https://docs.astral.sh/uv/). Kør i tre terminaler:

```bash
uv sync
uv run rateplan-api                                   # 1: API på http://127.0.0.1:5000
uv run rateplan create-user deb                       # 2: kun første gang
uv run rateplan import examples/eksempelprojekt.json
uv run streamlit run frontend/app.py                  # 3: frontend på http://localhost:8501
```

### Tests og kvalitet

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run pyright
```

De samme tjek kører i GitHub Actions ved hver push og pull request.

## Konfiguration

Alt sættes i `.env` – se [.env.example](.env.example).

- `API_KEY` – fælles nøgle mellem API og klienter. Lav en med
  `uv run python -c "import secrets; print(secrets.token_hex(32))"`.
- `ECONOMIC_MODE=mock` (standard) – fakturakladder får numrene `MOCK-1`, `MOCK-2` … og intet sendes ud.
- `ECONOMIC_MODE=live` – opretter rigtige kladder i e-conomic. Kræver tokens og numre fra e-conomic i `.env`.

## Arkitektur

```text
 Streamlit (frontend/)      CLI (rateplan/cli.py)        klienter – taler kun med API'et
          └──── httpx + X-API-Key ────┘
                       ▼
          Flask API (api.py) + Pydantic (schemas.py)     validér, kald, svar
             │              │               │
   calculator + money   database.py    invoicing.py
             │           (SQLite)      (mock / e-conomic)
         domain.py                                        rene dataklasser
```

| Fil                     | Ansvar                                                        |
| ----------------------- | ------------------------------------------------------------- |
| `rateplan/money.py`     | Pengeberegning med `Decimal` og øre-præcis fordeling          |
| `rateplan/domain.py`    | Dataklasser: projekt, fase, ydelse, underrådgiver, rate, plan |
| `rateplan/calculator.py`| Beregner rateplanen og kontrollerer, at summen passer         |
| `rateplan/schemas.py`   | Pydantic-validering af input og output                        |
| `rateplan/config.py`    | Læser indstillinger fra `.env`                                |
| `rateplan/database.py`  | Gemmer projekter, rater og brugere i SQLite                   |
| `rateplan/invoicing.py` | Fakturakladder: mock eller e-conomic bag en fælles `Protocol` |
| `rateplan/api.py`       | Flask REST API med API-nøgle                                  |
| `rateplan/api_client.py`| httpx-klient med danske fejlbeskeder (bruges af CLI og web)   |
| `rateplan/cli.py`       | Kommandoerne `due`, `import` og `create-user`                 |
| `rateplan/forms.py`     | Omsætter formular-tabeller til JSON (testbar uden Streamlit)  |
| `frontend/`             | Streamlit: login, projekter, rateplan, fakturering            |

## Designvalg

- **Decimal og øre-præcision** – ingen `float` i beregningerne. Raterne summer altid præcist til honoraret.
- **Kun kladder i e-conomic** – et menneske kontrollerer og bogfører. En bogført faktura kan ikke ændres.
- **Protocol for fakturering** – API'et ved ikke, om det taler med mock eller e-conomic. Systemet kan
  demonstreres og testes uden e-conomic-adgang.
- **SQLite** – ingen ekstra server, rigeligt til ét firma.
- **API som eneste indgang** – validering, beregning og adgangskontrol sker ét sted. Streamlit og CLI
  indeholder ingen forretningslogik.

## Kendte begrænsninger

- Projekter kan ikke redigeres – man sletter og opretter igen (kun før første faktura).
- Simpelt login uden roller. Næste skridt: single sign-on med firmaets Microsoft-konti.
- Ved to samtidige klik kan e-conomic i sjældne tilfælde få to kladder (databasen forhindrer dog
  dobbelt markering).
- SQLite har én skriver ad gangen – skift til Postgres, hvis det skal skaleres.

**Videreudvikling:** eksport af rateplan til Excel, import af eksisterende Excel-ark og
tidsregistrering mod fasebudget.
