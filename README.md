# SearchTheSciences

Checking various paper sources: one place to search scientific literature across NASA ADS, OpenAlex,
arXiv, PubMed, Semantic Scholar, Crossref, CORE and INSPIRE-HEP.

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
