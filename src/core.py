import re
import time

import requests
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

BASE = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
TOOL = 'apify-pubmed-search-extractor'
MAX_RESULTS = 200
MAX_QUERY = 1000
MAX_XML = 5_000_000
TIMEOUT = 30
RELATED_LIMIT = 5


def _txt(el):
    if el is None:
        return ''
    return ' '.join(''.join(el.itertext()).split())


def _parse_article(pa):
    mc = pa.find('MedlineCitation')
    if mc is None:
        return None
    art = mc.find('Article')
    if art is None:
        return None
    pmid = _txt(mc.find('PMID'))
    parts = []
    for at in art.findall('Abstract/AbstractText'):
        t = _txt(at)
        label = at.get('Label')
        if t:
            parts.append(f'{label}: {t}' if label else t)
    authors = []
    for au in art.findall('AuthorList/Author'):
        coll = _txt(au.find('CollectiveName'))
        if coll:
            authors.append(coll)
            continue
        name = ' '.join(x for x in (_txt(au.find('ForeName')), _txt(au.find('LastName'))) if x)
        if name:
            authors.append(name)
    pd = art.find('Journal/JournalIssue/PubDate')
    pub_date = ''
    if pd is not None:
        pub_date = _txt(pd.find('MedlineDate')) or ' '.join(
            x for x in (_txt(pd.find(k)) for k in ('Year', 'Month', 'Day')) if x)
    m = re.search(r'[0-9]{4}', pub_date)
    ids = {}
    for aid in pa.findall('PubmedData/ArticleIdList/ArticleId'):
        ids.setdefault(aid.get('IdType'), _txt(aid))
    doi = ids.get('doi', '')
    if not doi:
        for e in art.findall('ELocationID'):
            if e.get('EIdType') == 'doi':
                doi = _txt(e)
                break
    return {
        'pmid': pmid,
        'title': _txt(art.find('ArticleTitle')),
        'abstract': ' '.join(parts),
        'authors': authors,
        'authorsText': '; '.join(authors),
        'journal': _txt(art.find('Journal/Title')),
        'journalAbbrev': _txt(art.find('Journal/ISOAbbreviation')),
        'year': m.group(0) if m else '',
        'pubDate': pub_date,
        'volume': _txt(art.find('Journal/JournalIssue/Volume')),
        'issue': _txt(art.find('Journal/JournalIssue/Issue')),
        'pages': _txt(art.find('Pagination/MedlinePgn')),
        'doi': doi,
        'pmcid': ids.get('pmc', ''),
        'language': _txt(art.find('Language')),
        'publicationTypes': [_txt(x) for x in art.findall('PublicationTypeList/PublicationType') if _txt(x)],
        'meshTerms': [_txt(x) for x in mc.findall('MeshHeadingList/MeshHeading/DescriptorName') if _txt(x)],
        'keywords': [_txt(x) for x in mc.findall('KeywordList/Keyword') if _txt(x)],
        'url': f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/' if pmid else '',
    }


def _parse_xml(text):
    root = ET.fromstring(text)
    arts = []
    for pa in root.iter('PubmedArticle'):
        a = _parse_article(pa)
        if a:
            arts.append(a)
    return arts


def _get(path, params):
    r = requests.get(BASE + path, params=params, timeout=TIMEOUT, headers={'User-Agent': TOOL})
    r.raise_for_status()
    return r.json()


def _fetch(ids):
    r = requests.post(BASE + 'efetch.fcgi',
                      data={'db': 'pubmed', 'id': ','.join(ids), 'retmode': 'xml', 'tool': TOOL},
                      timeout=TIMEOUT, headers={'User-Agent': TOOL})
    r.raise_for_status()
    return _parse_xml(r.content)


def _related(ids):
    params = [('dbfrom', 'pubmed'), ('db', 'pubmed'), ('linkname', 'pubmed_pubmed'),
              ('retmode', 'json'), ('tool', TOOL)] + [('id', i) for i in ids]
    data = _get('elink.fcgi', params)
    out = {}
    for ls in data.get('linksets', []):
        src = str((ls.get('ids') or [''])[0])
        links = []
        for db in ls.get('linksetdbs') or []:
            if db.get('linkname') == 'pubmed_pubmed':
                links = [str(x) for x in db.get('links', []) if str(x) != src]
        out[src] = links[:RELATED_LIMIT]
    return out


def _row(a, query, total, related):
    row = {'status': 'ok'}
    row.update(a)
    row['relatedPmids'] = related.get(a['pmid'], [])
    row['query'] = query
    row['totalMatches'] = total
    return row


def _empty(status, message, pmid=None, query=None, total=None):
    return {'status': status, 'pmid': pmid, 'query': query, 'totalMatches': total, 'message': message}


def run(data: dict) -> list[dict]:
    if not isinstance(data, dict):
        raise ValueError('input must be an object')
    query = data.get('query')
    if query is not None and not isinstance(query, str):
        raise ValueError('"query" must be a string')
    query = query.strip() if query else None
    if query and len(query) > MAX_QUERY:
        raise ValueError(f'"query" is longer than {MAX_QUERY} characters')

    pmids = data.get('pmids')
    if pmids in (None, []):
        pmids = None
    else:
        if not isinstance(pmids, list):
            raise ValueError('"pmids" must be a list of PubMed IDs')
        clean = []
        for p in pmids:
            if isinstance(p, bool) or not isinstance(p, (str, int)):
                raise ValueError('each PMID must be a string or integer')
            s = str(p).strip()
            if not re.fullmatch(r'[0-9]{1,9}', s):
                raise ValueError(f'invalid PMID: {s!r} (digits only, e.g. 31452104)')
            if s not in clean:
                clean.append(s)
        if len(clean) > MAX_RESULTS:
            raise ValueError(f'"pmids" may contain at most {MAX_RESULTS} IDs')
        pmids = clean

    xml = data.get('pubmedXml')
    if xml is not None and not isinstance(xml, str):
        raise ValueError('"pubmedXml" must be a string')
    xml = xml.strip() if xml else None
    if xml and len(xml) > MAX_XML:
        raise ValueError(f'"pubmedXml" is longer than {MAX_XML} characters')

    given = sum(1 for x in (query, pmids, xml) if x)
    if given == 0:
        raise ValueError('provide one of "query", "pmids" or "pubmedXml"')
    if given > 1:
        raise ValueError('provide only one of "query", "pmids" or "pubmedXml"')

    max_results = data.get('maxResults', 20)
    if isinstance(max_results, bool) or not isinstance(max_results, int) or not 1 <= max_results <= MAX_RESULTS:
        raise ValueError(f'"maxResults" must be an integer from 1 to {MAX_RESULTS}')
    sort = data.get('sort', 'relevance')
    if sort not in ('relevance', 'pub_date'):
        raise ValueError('"sort" must be relevance or pub_date')
    include_related = data.get('includeRelated', False)
    if not isinstance(include_related, bool):
        raise ValueError('"includeRelated" must be true or false')

    if xml:
        try:
            arts = _parse_xml(xml)[:max_results]
        except (ET.ParseError, DefusedXmlException) as e:
            return [_empty('invalid_input', f'pubmedXml could not be parsed: {type(e).__name__}')]
        if not arts:
            return [_empty('not_found', 'no PubmedArticle records found in the XML')]
        return [_row(a, None, None, {}) for a in arts]

    try:
        total = None
        if query:
            res = _get('esearch.fcgi', {'db': 'pubmed', 'term': query, 'retmax': max_results,
                                        'sort': sort, 'retmode': 'json', 'tool': TOOL}).get('esearchresult', {})
            if res.get('ERROR'):
                return [_empty('invalid_input', f'PubMed rejected the query: {res["ERROR"]}', query=query)]
            ids = [str(x) for x in res.get('idlist', [])]
            total = int(res.get('count', len(ids)))
            if not ids:
                return [_empty('not_found', 'no PubMed articles match this query', query=query, total=0)]
            time.sleep(0.4)
        else:
            ids = pmids
        arts = _fetch(ids)
        related = {}
        if include_related and arts:
            time.sleep(0.4)
            try:
                related = _related([a['pmid'] for a in arts])
            except (requests.RequestException, ValueError):
                related = {}
    except requests.RequestException as e:
        return [_empty('upstream_error', f'NCBI request failed: {type(e).__name__}', query=query)]
    except (ET.ParseError, DefusedXmlException):
        return [_empty('upstream_error', 'NCBI returned an unreadable response', query=query)]

    rows = [_row(a, query, total, related) for a in arts]
    if pmids:
        found = {a['pmid'] for a in arts}
        for p in pmids:
            if p not in found:
                rows.append(_empty('not_found', 'PMID not found in PubMed', pmid=p))
    if not rows:
        return [_empty('not_found', 'no articles returned', query=query, total=total)]
    return rows
