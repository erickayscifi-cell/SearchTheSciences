# SearchTheSciences

SearchTheSciences is a personal research tool for exploring the scientific literature in bulk. It
queries NASA ADS, OpenAlex, arXiv, PubMed, Semantic Scholar, Crossref, CORE and INSPIRE-HEP from one
place, collects papers and their open data, and runs simple consistency checks, such as spotting values
that match common random-number generators or numbers that don't add up. Most oddities turn out to be
honest mistakes, placeholders, or poorly documented simulations. The aim is to support the open-data
practices that make this kind of checking possible.

## Background

Inspired by recent work showing that cheap, automated checks can catch problems peer review missed:

- [Blacklight: Hundreds of papers report randomly generated numbers as data](https://blacklight.science/posts/papers-report-rng-data/)
- [Casey Handmer: re-used images in Alzheimer's papers](https://science.caseyhandmer.com/alzheimers/)

## Setup (Windows, Python 3.12)

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

## API keys

Fill in your keys in `.env`. Git ignores `.env`, so never force-add it.
Code reads the keys with `sciences.config` (`from sciences.config import require`).
To see which keys are set (values are never printed): `python -m sciences.config`.

| Service | Variable | Needed? |
|---|---|---|
| NASA ADS | `ADS_API_TOKEN` | Yes |
| OpenAlex | `OPENALEX_API_KEY` | Yes (free) |
| PubMed / NCBI | `NCBI_API_KEY` | Optional, raises rate limit |
| Semantic Scholar | `SEMANTIC_SCHOLAR_API_KEY` | Optional, raises rate limit |
| CORE | `CORE_API_KEY` | Yes (free) |
| Crossref, NCBI, arXiv | `CONTACT_EMAIL` | Recommended (polite use) |
| arXiv, Crossref, INSPIRE-HEP | none | No key |

Where to get each key is listed in `.env.example`.
