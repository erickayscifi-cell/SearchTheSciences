# Which sciences are most prone to sloppiness? First-pass evidence

Run 2026-12-14. Code in this folder; numbers in `results/`. These are **field-level proxies**, not judgments of any paper or author. A flagged statistic can have an innocent explanation (corrections, one-tailed tests, extraction errors).

## Conjectures (before looking)

1. **Incentive + volume fields** (biomedicine, esp. cancer/molecular biology; applied CS/AI) have the highest misconduct and error rates: many papers per author, high pressure, images and benchmarks that are easy to fake, and they are targets for paper mills.
2. **Small-sample inferential fields** (psychology, neuroscience, clinical sub-fields) have the most *statistical* sloppiness (misreported p-values, p-hacking).
3. **Fields with strong shared-data norms** (genomics, ecology, physics, astronomy) are less sloppy because errors are easier to catch.
4. **Math, physics, humanities** have low measured sloppiness, partly because errors are rarely *detectable* by automated checks.

## Plan

| Hypothesis | Proxy | Source | Status |
|---|---|---|---|
| H1 misconduct/error volume | retractions per 10k articles, 2000-2022 | OpenAlex (Retraction Watch data), 72M articles | done |
| H2 statistical reporting errors | statcheck-style recomputation of p from t/F/r/χ²/z | 3,700 PMC open-access full texts, 14 fields | done |
| H3 p-hacking | excess of p in (.045,.050] vs (.040,.045] | same | done, too few p-values |
| H4 paper-mill fingerprints | "tortured phrases" in titles/abstracts per million | OpenAlex search, 2010-2023 | done |
| H5 transparency | repository link / accession in full text; "on request" only | PMC full texts | done |
| H6 field responds to retractions | citations after retraction vs matched controls | Crossref RW + OpenAlex | done |
| H7 money/pressure | funded share, quota pressure vs retraction rate | OpenAlex | done |
| Next | GRIM tests; image-duplication rates; replication-project results by field; claim drift | OpenAlex refs, Crossref | not yet |

## Results

**H1 Retractions per 10k articles** (excluding Hindawi+IEEE mass retractions in second column)

| Field | per 10k | excl. Hindawi/IEEE |
|---|---|---|
| Biochem, Genetics & Mol. Bio | 23.1 | 21.3 |
| Computer Science | 16.4 | 11.4 |
| Decision Sciences | 13.2 | 9.7 |
| Pharmacology/Toxicology | 12.4 | 10.2 |
| Neuroscience | 9.0 | 7.9 |
| Medicine | 7.8 | 5.9 |
| ... Physics & Astronomy | 2.7 | 2.5 |
| Psychology | 2.6 | 2.2 |
| Social Sciences | 1.8 | 1.1 |
| Arts & Humanities | 0.6 | 0.4 |

Subfields stand out more: **Cancer Research 104 per 10k (≈1 in 100 articles retracted)**, Computer Vision 28, Cell Biology 21, Inorganic Chemistry 21, AI 20, Anesthesiology 18, Molecular Biology 18. Full list: `results/retractions_by_field.json`.

**H2 Statistical consistency** (only fields that report APA-style stats have enough tests)

| Field | papers w/ tests | tests | inconsistent % (95% CI) | gross (flips p<.05) % | papers with ≥1 gross |
|---|---|---|---|---|---|
| Neuroscience | 44 | 628 | 15.3 (12.7-18.3) | 2.5 | 18% |
| Psychology | 69 | 655 | 8.4 (6.5-10.8) | 0.9 | 7% |
| Computer Science | 11 | 161 | 9.3 | 1.2 | 9% |
| Others | ≤12 each | | too few to rank | | |

Psychology's 8% matches the published statcheck literature (~10%, Nuijten et al. 2016). Neuroscience looks worse, but errors cluster in a few papers (one paper has 14 flags), so the real CI is wider than shown.

**H3 p-hacking bump**: only 6-44 exact p-values in .040-.050 per field; ratios (0.1-3.5) are noise. Needs a dedicated, much larger p-value sample.

**H4 Tortured phrases per million articles**: Computer Science 37, Health Professions 28, Biochem 6, Decision Sci 6, Medicine 3.5, most others ≤3. Caveat: the phrase list is CS- and medicine-flavoured, so this is biased toward those fields.

**H5 Data sharing** (share of full texts with a repository link or accession): Agri & Bio 24%, CS 22%, Biochem 20%, Neuroscience 18%, Env. Sci 17% ... Psychology 10%, Social Sci 7%, Economics 7%, Nursing 4%, Dentistry 4%, **Medicine 2%**. Medicine is partly explained by patient-privacy rules.

## Tentative ranking (most concern first)

1. **Cancer and molecular/cell biology**: top retraction rates by far, paper-mill target. Confirms conjecture 1.
2. **Applied CS/AI** (computer vision, networks, information systems): high retractions even after removing IEEE/Hindawi sweeps, most tortured phrases. Confirms conjecture 1.
3. **Pharmacology, anesthesiology, oncology**: high retractions.
4. **Neuroscience**: moderate retractions, highest statistical inconsistency rate measured.
5. **Clinical medicine, nursing, dentistry**: moderate retractions, lowest data sharing.
6. **Psychology**: statistical errors are common, but retractions are low and the field has reformed most visibly (preregistration, open data).
7. **Lowest measured**: physics, math, earth science, economics, humanities. Conjecture 4 applies: low numbers partly mean errors are hard to detect, not absent.

Conjecture 3 is partly supported: Agri/Bio and genomics share data most and have mid-to-low retraction rates. Biochem is the exception (high sharing *and* high retractions).

## Round 2 (requested follow-ups)

**H6 Citing papers after they are retracted** (`retracted_citations.py`). Retraction dates come from the Retraction Watch data in Crossref (83k records). Sample: papers published 2010-2017 and retracted 2014-2019. Citation rate from two years after retraction onward is compared with the rate before retraction, then divided by the same ratio for non-retracted papers from the same field and year (to remove normal citation ageing). "Retained" means the share of expected citations a retracted paper still gets. 0 means citations stopped; 1 means the retraction changed nothing.

| Field | n | retained | still cited ≥1/yr |
|---|---|---|---|
| Dentistry | 44 | 0.67 | 52% |
| Neuroscience | 88 | 0.43 | 58% |
| Environmental Science | 82 | 0.43 | 57% |
| Energy | 45 | 0.42 | 58% |
| Agri & Bio Sci | 102 | 0.36 | 55% |
| Social Sciences | 67 | 0.35 | 34% |
| Pharmacology/Toxicology | 41 | 0.35 | 44% |
| Materials Science | 155 | 0.34 | 46% |
| Medicine | 765 | 0.32 | 48% |
| Chemistry | 93 | 0.27 | 34% |
| Immunology & Microbiology | 83 | 0.26 | 53% |
| Computer Science | 62 | 0.25 | 32% |
| Physics & Astronomy | 49 | 0.25 | 31% |
| Engineering | 261 | 0.22 | 34% |
| Biochem, Genetics & Mol. Bio | 550 | 0.18 | 49% |

_Corrected run: the first version also counted some publisher-deposited Crossref records whose "retraction" date was really the publication date. Now only Retraction Watch dates are used (61k records)._

Every field keeps citing retracted work. Retracted papers still get 18-67% of the citations they would otherwise get, and about half are still cited at least once a year. Biochemistry has the most retractions but cuts citations hardest; dentistry, neuroscience and environmental science respond least. Fields with n<100 are noisy. Some post-retraction citations are critical ("this was retracted"), which this count cannot tell apart.

**H7 Money and pressure vs retractions** (`funding_pressure.py`, 221 subfields with ≥50k articles)

- Subfields where more papers name a funder have higher retraction rates (Spearman ρ = 0.42, p < 1e-9), and the link holds outside China (ρ = 0.59).
- In 198 of 221 subfields, funded papers are retracted more often than unfunded ones.
- Publication-quota pressure is a stronger correlate. The share of papers with a China-affiliated author tracks retraction rate (ρ = 0.57). In Cancer Research, papers with a China affiliation are retracted at 401 per 10k vs 13.5 per 10k for the rest, which fits the documented hospital-promotion paper requirements and paper-mill market there. This is about an incentive system, not about people.
- Caveats: funder data is incomplete and better for some publishers; paper-mill papers often list real grants; heavily funded fields also get more scrutiny, so more of their errors are found. Correlation across subfields, not cause.

The "follow the money" intuition holds in the data: the more money and career pressure ride on publication counts, the higher the retraction rate.

## Checker 1: 2023-24 cancer and molecular biology papers citing retracted work

`zombie_citations.py`. Takes the 9,983 retracted papers in Cancer Research, Oncology, Molecular Biology and Cell Biology, keeps the 4,542 with a Retraction Watch retraction date up to 2022, and finds every 2023-24 article that cites one **at least two calendar years after its retraction**.

- 3,923 papers (any field) cite 1,802 distinct retracted papers 4,090 times.
- Within the four subfields: 2,144 of 367,117 articles, or **5.8 per 1,000**.
- **Hand check** (`spotcheck_zombies.py`, 25 random flagged citations with PMC full text): in **0 of 23** with readable context did the citing sentence mention the retraction. All used the retracted finding as supporting evidence. In 15 of 25 the reference list itself shows the paper was retracted, so the information was right there.
- Journals with the highest rate (≥300 in-scope articles): Pathology - Research and Practice (46 per 1,000), Translational Oncology (38), Journal of Cancer (29), Discover Oncology (26), Cancer Cell International (26), Molecular Biology Reports (25). Full list: `results/zombie_by_journal.csv`.
- Most-cited retracted papers in 2023-24: a 2020 review of PI3K/AKT/mTOR signalling (retracted 2021, cited 121 times), a 2014 Hindawi review on apoptosis (retracted 2020, 106), and the 2011 Nature piperlongumine paper (retracted 2018, 42). See `results/zombie_top_cited.csv`.

Limits: OpenAlex reference lists are incomplete (this undercounts); two years is a generous grace period; a journal rate reflects both its authors and its reference checks. The per-paper CSV is for checking journals' processes, not for judging individual authors: one stale citation in a long reference list is a lapse, not misconduct.

## Case studies: what sits around the most-cited retracted papers

Retraction Watch reasons for the 15 retracted papers most cited in 2023-24 split into two kinds. Some were retracted for **plagiarism** (the top two, both reviews): copying is sloppy, but the copied science may be fine. Others were retracted for **data or image problems**, where the science itself is in doubt. Two targets follow from that.

### Case B: piperlongumine (`case_piperlongumine.py`)

Raj et al., Nature 2011, "Selective killing of cancer cells by a small molecule targeting the stress response to ROS", retracted 2018 (data/image concerns). Corpus: 557 OpenAlex articles/reviews on piperlongumine, 2012-2026; 203 with PMC full text.

1. **Echo chamber.** Before the retraction, 76% of piperlongumine papers cited it, and it was the field's most-cited source (34% of all papers). After 2020, 12.5% still cite it. The field mostly moved on, but slowly: 2019-2020 were still around 30%.
2. **Claim drift.** In 2019+ full texts, 25 papers state piperlongumine is *selective* for cancer cells over normal cells; 17 state it without any hedge, and **none** mention that the original evidence was retracted or contested. 9 of those cite the retracted paper for it, and 0 of those note the retraction. One 2023 paper on SARS-CoV-2 builds its central hypothesis on "PL selectively kills cancer cells but not normal cells by inducing ROS", citing the retracted paper. The selectivity idea is also supported by unretracted papers (e.g. a 2013 glioblastoma study), so the claim isn't baseless; the problem is that it gets repeated without checking.
3. **Retracted references.** 30% of 2020+ piperlongumine papers cite at least one retracted paper (73 distinct retracted references). A second retracted piperlongumine paper (lung tumour / NF-kB, 2016) is still among the field's top 10 sources.
4. **Stats.** 0 APA-style test statistics in 203 full texts: cell-biology papers report "p < 0.05" with bar charts, so statcheck can't run. GRIM needs integer-scale data, which these papers don't have. This field needs image forensics, not stats checks.
6. **Spin.** 14 of 125 2019+ abstracts claim selectivity; in 3 the full text shows no test on any normal/non-cancer cell line (regex check, rough).

### Claim chain: does "piperlongumine spares normal cells" survive without the retracted paper? (`claim_chain.py`)

Sentences stating the selectivity claim were pulled from 203 open-access full texts, with the references each sentence cites, and chains were followed back to their roots (X cites Y cites Z). Interactive map: `results/claim_chain_piperlongumine.html`.

- 53 papers state the claim.
- **12 independent studies** (2013-2024, no shared author with the retracted paper) tested piperlongumine on normal cells themselves and report selectivity. So the claim does not rest on the retracted paper alone.
- But **13 of 53** (25%) trace the claim only to the retracted paper or its lab's 2012 follow-up, **5** cite both, and **17** state it with no citation at all. Only 8 show their own evidence.
- The retracted paper is still the single most-cited source for the sentence (16 claim citations, vs 4 for the next).

Limits: open-access only; pattern-matched sentences; "tested normal cells" judged from full text, title or abstract; same lab = a shared author.

### Claim chains built on "just significant" results (`weak_premises.py`, `marginal_chains.py`)

Scanned 87,500 OpenAlex articles (1995-2018, 500+ citations) in 6 fields. Among abstracts that report p-values, 10-18% report *only* marginal ones (all between .01 and .05): Neuroscience 17.7%, Biochem 14.5%, Psychology 14.3%, Social Sci 13.0%, Medicine 10.8% (1,042 papers), Economics 10% (n=20). Psychology/economics abstracts rarely report p-values, so medicine dominates the candidate list.

Four candidates followed to the larger trials that tested them (map: `results/marginal_claim_chains.html`):

| Claim | Original | Later test | Citers after the later test that don't cite it |
|---|---|---|---|
| Cooling after cardiac arrest helps | Bernard 2002 (n=77, p=0.046) + HACA 2002 | TTM2 2021 (n=1,850): no benefit | 53% of 760 |
| Tenofovir gel prevents HIV | CAPRISA 004 2010 (p=0.017) | VOICE 2015, FACTS 001 2018: no protection | 59% of 890 |
| Low vitamin D causes heart disease | Framingham 2008 (observational, p=0.01) | VITAL 2019 RCT (n=25,871): null | 80% of 619 |
| PSA screening cuts deaths (**control, held up**) | ERSPC 2009 (p=0.04) | ERSPC 2014: effect held | 82% of 1,953 |

The originals keep being cited for years (cooling: ~240-370/yr after TTM2; vitamin D: 60-100/yr after VITAL). But the control shows that not citing the follow-up is also normal when the result held, so the gap alone is not proof of misstatement; the next step is reading how the post-null citers phrase the claim.

### Long claim chains back to retracted papers (`long_chains.py`, `chain_report.py`)

Hop-by-hop tracing through ~18,000 PMC open-access full texts. A link X -> Y counts only if a sentence in X cites Y and carries the claim (keyword groups per case); from the second link on X must not cite the retracted original. Map: `results/long_claim_chains.html`.

| Retracted paper | Direct citers carrying claim | 3+ paper chains | Middle link a review only | ...after retraction | Longest |
|---|---|---|---|---|---|
| Piperlongumine, Nature 2011 (retr. 2018) | 71 | 29 | 2 | 1 | 3 |
| LOX/hypoxia/metastasis, Nature 2006 (retr. 2020) | 86 | 17 | 2 | 1 | 3 |
| CRISPR unexpected mutations, Nat Methods 2017 (retr. 2018) | 14 | 1 | 0 | 0 | 3 |
| MMR-autism, Lancet 1998 (retr. 2010) | 138 | 43 | 21 | 21 | 4 |

Most second-hand repeats stop after one middle paper, and that middle paper is usually a study with its own data (independent support). The risky pattern is a pure relay: a review restates the retracted finding and a later paper cites only the review. Examples: a 2016 review states "LOX is essential for driving hypoxia-induced metastasis" citing the retracted paper, and a 2022 review repeats it citing only the 2016 review; a 2014 review relays the piperlongumine result and a 2021 review generalises it. The MMR chains are long but pass the claim on as history or as discredited. Limits: open access only, capped citers per hop, keyword matching.

### Claim chains at scale: 94 retracted papers (`select_retracted.py`, `long_chains.py batch`, `chains_batch_report.py`)

The 100 most-cited papers retracted for data/image/results problems (94 after dropping retract-and-replace), claim pattern auto-built from title terms, reviews followed first. Page: `results/claim_chains_at_scale.html`.

- Loose matching (2 of 4 title terms): 4,480 direct citing sentences, 1,464 second-hand links after retraction with no mention of doubts. A hand check of 30 random links found only 1-2 that carried the retracted claim (~5%), i.e. on the order of 100 real links, wide uncertainty.
- Strict matching (3 title terms + wording overlap with the previous link): 12 chains, 5 after retraction. Misses paraphrases.
- Real example: Rubio et al. 2005 (Cancer Research, "Spontaneous human adult stem cell transformation", retracted 2010 for contamination) is relayed by a 2019 review and then a 2021 review citing only that review; and a 2017 paper cites a 2011 review that *corrects* the finding as support for the original claim.
- Reliable counting needs each link judged by a reader (person or language model); keyword matching captures topic, not claim.

### Case A: paper-mill look-alikes (`case_papermill.py`)

Paper mills produce templated papers ("miR-X suppresses Y cancer via targeting Z"). Retraction Watch tags 2,959 cancer/molecular/cell biology retractions as paper-mill.

- Trained a text classifier (title + abstract) on 1,120 paper-mill papers retracted **by 2022** vs 23,434 random 2016-2021 articles from the same subfields.
- **Time-split test:** on 1,451 paper-mill papers retracted **in 2023 or later** (never seen in training), AUC = 0.83. Flagging the top 5% of ordinary papers would have caught **49%** of the future retractions, years before they happened; the top 10% catches 63%.
- The in-sample AUC (0.99) is inflated: the model partly learns topic (microRNA, lncRNA, "silencing", PI3K/Akt), so many honest miRNA papers also score high. A high score means "written like known mill output", nothing more.
- Journals with the most high-scoring, unretracted 2016-21 papers: Oncology Letters, Molecular Medicine Reports, OncoTargets and Therapy, Eur. Rev. Med. Pharmacol. Sci., Oncology Reports, Cancer Management and Research. The per-paper list is kept out of the repo (in the project folder only) because it is a screening queue, not a finding.

### Plan: who to target and how

Target **claims, journals and paper families**, not people:

1. **Piperlongumine selectivity claim**: list which unretracted primary studies actually test cancer vs normal cells, and whether they replicate. That says whether the claim survives without the retracted paper. Outcome: a short evidence map.
2. **Paper-mill look-alikes**: take the top ~200 candidates from the 3 highest-scoring journals and run independent checks that don't depend on wording: reused figures across papers (image-duplication tools), misidentified cell lines (ICLAC register), wrong primer/reagent sequences (Seek & Blastn-style), and whether they are already flagged on PubPeer. Only papers that fail an independent check would count.
3. **Journal processes**: for the worst journals from Checker 1 and Case A, measure whether retraction-aware reference checks exist (stale-citation rates over time), and report rates per journal.
4. **Where findings go**: confirmed problems go to the journal's research-integrity contact or a PubPeer comment stating only verifiable facts (e.g. "Figure 2B duplicates Figure 4 of DOI X"). No public lists of suspected authors.

## Caveats

- Retractions measure *detection × misconduct × error*, and track sleuthing effort (image forensics in biology, paper-mill hunts in CS) and publisher sweeps, not just sloppiness. OpenAlex field tagging is automatic.
- PMC sample is biomedical-leaning and open-access only; CS/engineering/economics papers in PMC are atypical for those fields.
- statcheck-style checks miss errors in tables and non-APA formats, and can flag legitimate adjustments (Bonferroni, Greenhouse-Geisser).
- None of these proxies says anything about an individual paper or author.
