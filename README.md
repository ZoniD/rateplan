# Rateplan

Rateplaner for rådgiverhonorarer – fra honorar til fakturakladde i e-conomic.

> 🚧 Under udvikling (eksamensprojekt, Python Elective, EK, efterår 2026).

## Problemet

Rådgiverhonorarer på byggeprojekter faktureres som månedlige rater over flere år. I dag beregnes
rateplanen i et Excel-ark pr. projekt, og hver rate tastes manuelt ind i e-conomic. Det giver
afrundingsfejl, intet samlet overblik og dobbeltarbejde.

## Løsningen

- Beregner en øre-præcis rateplan ud fra faser, fordelingsydelser og underrådgivere
- Viser på tværs af alle projekter, hvad der skal faktureres i en given måned
- Opretter fakturakladden direkte i e-conomic og gemmer fakturanummeret

## Kom i gang

Kræver [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/ZoniD/rateplan.git
cd rateplan
uv sync
cp .env.example .env   # udfyld API_KEY
uv run pytest
```

Flere instruktioner (API, Streamlit, Docker) følger, efterhånden som projektet bygges.
