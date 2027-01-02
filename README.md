# PubMed Scraper: Search Articles & Abstracts

Search PubMed (36M+ biomedical citations) or look up a list of PMIDs and get clean, flat rows: title, full abstract, authors, journal, publication date, DOI, PMC ID, MeSH terms, keywords, publication types and optional related-article PMIDs. Ready for CSV, Excel, JSON or a database. Data comes from the official, free NCBI E-utilities API, so there is no scraping and no blocking.

## What you can do

- **Search**: any PubMed query, including field tags and boolean operators (`metformin[Title] AND 2023[dp]`).
- **Look up PMIDs**: paste up to 200 PMIDs and get one row per article.
- **Parse PubMed XML**: already have a PubMed XML export? Paste it in `pubmedXml` and get the same clean rows without any network call.
- **Related articles**: optionally add up to 5 PubMed 'similar article' PMIDs per row.

Use exactly one of `query`, `pmids` or `pubmedXml` per run.

## Input example

```json
{
  "query": "CRISPR sickle cell disease",
  "maxResults": 20,
  "sort": "pub_date",
  "includeRelated": true
}
```

| Field | Type | Notes |
|---|---|---|
| query | string | PubMed search syntax, max 1000 characters |
| pmids | array | digits only, max 200 |
| pubmedXml | string | PubmedArticleSet XML, max 5,000,000 characters |
| maxResults | integer | 1 to 200, default 20 |
| sort | string | `relevance` (default) or `pub_date` (query only) |
| includeRelated | boolean | adds up to 5 related PMIDs per article |

## Output example

```json
{
  "status": "ok",
  "pmid": "12345",
  "title": "Aspirin and heart health.",
  "abstract": "BACKGROUND: Aspirin is common. RESULTS: It helped.",
  "authors": ["Jane Smith", "Test Consortium"],
  "authorsText": "Jane Smith; Test Consortium",
  "journal": "Journal of Tests",
  "journalAbbrev": "J Test",
  "year": "2021",
  "pubDate": "2021 Mar",
  "volume": "10",
  "issue": "2",
  "pages": "100-110",
  "doi": "10.1000/test.1",
  "pmcid": "PMC999",
  "language": "eng",
  "publicationTypes": ["Journal Article"],
  "meshTerms": ["Aspirin"],
  "keywords": ["cardiology"],
  "url": "https://pubmed.ncbi.nlm.nih.gov/12345/",
  "relatedPmids": [],
  "query": null,
  "totalMatches": null
}
```

Every row has a `status`:

- `ok`: an article row.
- `not_found`: nothing matched (a single row), or a requested PMID does not exist.
- `invalid_input`: PubMed rejected the query or the XML could not be parsed.
- `upstream_error`: NCBI was unreachable or returned an error; try again later.

In query mode, `totalMatches` is the total number of PubMed hits, which may be more than the rows returned.

## Pricing

US$0.02 per run (one search, lookup or parse of up to 200 articles), plus normal Apify platform usage.

## Limits

- Up to 200 articles per run. For more, split the query by date range (`2023[dp]`, `2024[dp]`).
- Only articles in PubMed with an abstract-bearing record return abstracts; some records have none (empty `abstract`).
- Abstracts and titles are the property of their publishers; use them in line with the NLM data policy and your local copyright rules.
- The tool follows NCBI's public rate limit (no API key) and does not work around it.
- Invalid input (for example a non-numeric PMID or no query at all) fails the run with a clear message.

## For AI agents (MCP)

This Actor can be called as an MCP tool through Apify's MCP server. One call performs one complete job and returns rows that each include a `status` field, so an agent can tell 'no results' (`not_found`) from a failure (`upstream_error`, `invalid_input`). One call costs US$0.02.

Copy-paste input:

```json
{"query": "metformin[Title] AND 2023[dp]", "maxResults": 10, "includeRelated": false}
```

To fetch known papers instead: `{"pmids": ["31452104", "33301246"]}`.

## Credits

Data: [PubMed](https://pubmed.ncbi.nlm.nih.gov/) via the NCBI E-utilities API, provided by the U.S. National Library of Medicine (see the NLM/NCBI data usage policies). Libraries: `requests` (Apache-2.0) and `defusedxml` (PSF License). This Actor is not affiliated with or endorsed by NCBI or NLM.


---
**Hosted version:** [Apify Store](https://apify.com/chun_yung_lo/pubmed-search-abstract-extractor) · **Docs:** [https://chunyunglo.github.io/afw-tools/pubmed-search-abstract-extractor/](https://chunyunglo.github.io/afw-tools/pubmed-search-abstract-extractor/)
