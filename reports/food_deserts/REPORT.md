# Food desert papers: copying vs. parroting

**Corpus:** 95 open-access papers with full text (54 PubMed Central, 41 CORE: articles, theses, reports), de-duplicated by DOI/title.
Re-create with `python -m sciences.fetch_corpus "food desert" --out corpus/food_deserts`, then
`python -m sciences.similarity corpus/food_deserts --report reports/food_deserts`.

**Method:** reference lists stripped; verbatim = shared 8-word shingles merged into passages of 12+ words;
near-duplicate = TF-IDF sentence cosine >= 0.75; "same claim, reworded" = cosine >= 0.5 across 3+ papers.
Matches are labelled boilerplate (licences, repository cover pages, software/stat-method lines), citation,
stock (in 4+ papers) or text. Pairs are judged on "text" matches only.

## Verdict

**No clear copying between independent papers.** Across ~4,400 paper pairs, the only substantial overlap is:

| Pair | What | Evidence |
|---|---|---|
| CORE18984418 "“Food Desert” American Samoa: Assessing Food Desert at School Locations" ↔ CORE7301165 "Food Desert: Does It Exist In American Samoa?" | Same author (Asifoa-Lagai), same study: poster/report versions. Self-reuse, not plagiarism. | 63% of the shorter text shared; 17 near-identical sentences, e.g. "The business sector has a goal of making profits and with price of oil increasing every year, so has the prices of food." (identical in both) |

Every other verbatim overlap is 12–16 words: a shared citation, a quoted definition, or repository boilerplate.

## Parroting (shared stock wording)

What papers *do* repeat is the same handful of definitions, often word for word:

| Stock text | Papers |
|---|---|
| USDA rule: low access = >1 mile (urban) / >10 miles (rural) from a supermarket | 14 |
| "low-income, low-access" (USDA LILA tracts) | 11 |
| "limited access to affordable and nutritious food" (USDA/Michelle Obama definition) | 7 |
| USDA 2009 Report to Congress, *Measuring and Understanding Food Deserts…* | 5 |
| FAO: food security exists "when all people, at all times, have physical, social and economic access…" | 4 |

Examples of near-verbatim lines in unrelated papers:
- "Low-access tracts have at least 500 people or 33% of the population living more than 1 mile away from the nearest supermarket, supercenter, or large grocery store in urban areas, or 10 miles away in rural areas." (4 papers)
- "Low-income tracts have … a poverty rate of 20% or more, a median family income less than 80% of the state-wide median…" (5 papers)
- "Food insecurity is defined … as 'limited or uncertain availability of nutritionally adequate and safe foods…'" (3 papers)

These are quoted agency definitions, so expected; the field leans heavily on one USDA framing.
Other repeats are methods boilerplate (Likert scales, "two-tailed, significance 0.05", STROBE, SPSS/SAS lines).

## Files
- `pairs.csv`: flagged paper pairs with verdicts
- `verbatim_passages.csv`: every shared passage (12+ words) with its label
- `near_sentences.csv`: near-identical sentence pairs (cosine >= 0.75)
- `parroted_claims.json`: sentences whose claim recurs, reworded, in 3+ papers

## Limits
Open-access only; PMC skews toward public health. TF-IDF catches rewording that keeps vocabulary, not deep paraphrase
(sentence embeddings would; not installed here). CORE PDF text is noisy, so a few citations may slip through as "text".
