# jetcite

American legal citation parser and linker. Parses legal citations from text, generates URLs to official government sources or reliable aggregators like courtlistener.com, and optionally verifies that URLs resolve.

## Not an Official Court Product

jetcite is an independent, open-source project published by an individual in a
personal capacity as legal-educational software, consistent with Rule 3.1 of the
North Dakota Code of Judicial Conduct. It is not authorized, endorsed, or maintained
by the North Dakota Supreme Court or any court. Parsed citations and generated links
are machine-generated and may be inaccurate or incomplete — verify against the
official source before relying on them. It is not legal advice.

## Install

```bash
pip install -e .
```

## CLI Usage

```bash
# Single citation → URL
jetcite "585 N.W.2d 123"
jetcite "N.D.C.C. § 12.1-32-01"
jetcite "2024 ND 156"

# Batch scan a document
jetcite --scan document.md
jetcite --scan - < brief.txt
cat opinion.txt | jetcite --scan -

# Output formats
jetcite --format json "2024 ND 156"
jetcite --scan document.md --format table
jetcite --scan document.md --format json

# Options
jetcite --verify "42 U.S.C. § 1983"    # HTTP-check the URL
jetcite --open "2024 ND 156"            # open in browser
jetcite --from-clipboard                 # read from clipboard (cross-platform)
jetcite --all-sources "2024 ND 156"     # show all URLs, not just primary
jetcite --prefer ndlaw "2024 ND 156, ¶ 12"  # link to ndlaw.org instead
```

### Link preference: official sites or ndlaw.org

Every North Dakota authority that [ndlaw.org](https://ndlaw.org) serves also
gets an `ndlaw` source: a `https://ndlaw.org/cite/{citation}` link, which
ndlaw.org resolves to the authority's page, scrolled to the pinpoint
(`¶ 17`, a reporter page, a rule subdivision) where the page has that
anchor. Each ndlaw.org page links to the official source.

Which link a reader gets is `Citation.link_url`, set by the preference:

| Preference | `link_url` for ND opinions, court rules, N.D.C.C., N.D.A.C. |
|---|---|
| `official` (default) | the official site (ndcourts.gov, ndlegis.gov), as before |
| `ndlaw` | the ndlaw.org resolver link, with this occurrence's pinpoint |

Set it per call (`scan_text(text, prefer="ndlaw")`, `lookup(...,
prefer="ndlaw")`, `--prefer ndlaw`) or for every jetcite consumer on a
machine with `JETCITE_PREFER=ndlaw` in the environment; an explicit argument
wins. The N.D. Constitution keeps its ndconst.org link and session laws their
ndlegis.gov volume PDF under either preference. A North Western Reporter cite
gets an ndlaw.org link only on evidence that it is North Dakota authority (a
parallel ND cite, or a `(N.D. 1994)` parenthetical).

The preference never changes `sources[0]` (the legacy dict's `url`): that
stays the official, fetchable URL. ndlaw.org links are link-only: jetcite
never fetches or verifies them (ndlaw.org's robots.txt disallows automated
fetching), and consumers that store `sources[0]` see no change.

## Python API

The library exposes two main functions at the top level:

```python
from jetcite import lookup, scan_text
```

### `lookup(text) → Citation | None`

Parse a single citation string. Returns the first match, or `None`.

```python
from jetcite import lookup

cite = lookup("585 N.W.2d 123")
if cite:
    print(cite.normalized)        # "585 N.W. 2d 123"
    print(cite.cite_type.value)   # "case"
    print(cite.sources[0].url)    # "https://www.ndcourts.gov/..."
    print(cite.sources[0].name)   # "ndcourts"
```

### `scan_text(text) → list[Citation]`

Scan a document for all citations. Returns deduplicated results in document order with parallel citations detected and linked.

```python
from jetcite import scan_text

text = """The court held in 2024 ND 156, 10 N.W.3d 500, that
N.D.C.C. § 1-02-13 requires plain language interpretation."""

for cite in scan_text(text):
    print(cite.normalized, "→", cite.sources[0].url)
    if cite.parallel_cites:
        print(f"  (same case as {', '.join(cite.parallel_cites)})")
```

### `Citation.to_dict() → dict`

Convert a citation to a plain dictionary for JSON serialization:

```python
import json
from jetcite import scan_text

citations = scan_text(document_text)
print(json.dumps([c.to_dict() for c in citations], indent=2))
```

Output:

```json
[
  {
    "raw_text": "2024 ND 156",
    "cite_type": "case",
    "jurisdiction": "nd",
    "normalized": "2024 ND 156",
    "parallel_cites": ["10 N.W. 3d 500"],
    "sources": [
      {"name": "ndcourts", "url": "https://www.ndcourts.gov/supreme-court/opinion/2024ND156"},
      {"name": "courtlistener", "url": "https://www.courtlistener.com/c/ND/2024/156/"}
    ]
  }
]
```

## Using jetcite from a Claude Skill

### As an imported library

If jetcite is installed in the skill's Python environment, import and call directly:

```python
# In your skill's Python script
from jetcite import lookup, scan_text
import json

def find_citations(text: str) -> str:
    """Scan text for legal citations and return JSON results."""
    citations = scan_text(text)
    return json.dumps([c.to_dict() for c in citations], indent=2)

def get_url(citation_text: str) -> str:
    """Look up a single citation and return its primary URL."""
    cite = lookup(citation_text)
    if cite and cite.sources:
        return cite.sources[0].url
    return ""
```

### As a subprocess

If you can't install jetcite as a dependency, call the CLI:

```python
import subprocess
import json

def find_citations(text: str) -> list[dict]:
    result = subprocess.run(
        ["jetcite", "--scan", "-", "--format", "json"],
        input=text, capture_output=True, text=True
    )
    return json.loads(result.stdout) if result.returncode == 0 else []

def get_url(citation: str) -> str:
    result = subprocess.run(
        ["jetcite", citation],
        capture_output=True, text=True
    )
    return result.stdout.strip() if result.returncode == 0 else ""
```

### Bundling the source

To include jetcite directly in a skill without installing it as a package, copy the `src/jetcite/` directory into your skill and import from it. The library has no runtime dependencies beyond `click` (CLI only) and `httpx` (verification only). The core parsing and URL generation (`scanner.py`, `patterns/`, `sources/`, `models.py`) are pure Python with no external dependencies.

### Network egress in sandboxed environments (Claude Cowork / Claude Code)

Citation *parsing* and URL *generation* are fully offline. But a few features
make outbound HTTP requests, and sandboxed Claude environments route all egress
through a filtering proxy with a domain allowlist. If the target host is not on
the allowlist, the request is rejected at the proxy (HTTP 403 on CONNECT) and
jetcite degrades silently to a less specific result.

The feature most users notice: by default a scan resolves each ND opinion's
search URL to the **direct opinion PDF URL** (e.g.
`…/supreme-court/opinions/114404`) by fetching `www.ndcourts.gov`. With that host
blocked, the citation keeps the one-click-away *search* URL
(`…/opinions?cit1=2008&citType=ND&cit2=144…`) instead. (jetcite also works with
no `httpx` installed — it falls back to the standard-library `urllib`, which uses
the same proxy.)

**To allowlist the domains in Claude Cowork:** open the sandbox settings →
**Allow network egress** → **Domain allowlist** → **Additional allowed domains**,
and add the hosts below. In local Claude Code, set the same hosts under
`sandbox.network.allowedDomains` in `.claude/settings.json`.

Two things that commonly trip people up:

- **A bare domain does not match its subdomains.** jetcite requests
  `www.ndcourts.gov`, so an allowlist entry of `ndcourts.gov` alone will still
  403. Use the wildcard `*.ndcourts.gov` (or list the exact host
  `www.ndcourts.gov`).
- **The allowlist is read when the session starts.** Editing it does not
  reconfigure an already-running sandbox — start a **new** session after
  changing it.

Recommended entries (the canonical list lives in
[`src/jetcite/NETWORK.md`](src/jetcite/NETWORK.md), which ships with every
vendored copy):

| Allowlist entry | Enables |
|-----------------|---------|
| `*.ndcourts.gov` | Direct ND opinion PDF URLs (default scan behavior); ND rule and case-record links |
| `www.courtlistener.com` | Case-law fallback URLs and source verification |
| `supreme.justia.com` | U.S. Reports opinion pages |
| `www.law.cornell.edu` | Federal rule pages (FRCP, FRE, etc.) |
| `www.govinfo.gov` | U.S. Code, Public Law, Statutes at Large and Federal Register links |
| `www.ecfr.gov` | C.F.R. section links |
| `ndlegis.gov` | NDCC, NDAC |
| `ndconst.org` | ND Constitution |
| `constitution.congress.gov` | U.S. Constitution (Constitution Annotated, Library of Congress — official) |
| `constitutioncenter.org` | U.S. Constitution |

This list is enforced by `tests/test_egress.py`: if a future source module adds
a new host, the test fails until the host is added to `EGRESS_ALLOWLIST` and to
both this table and `NETWORK.md`.

At minimum, add `*.ndcourts.gov` — it is the only host needed for the default
ND opinion PDF resolution. To verify the allowlist took effect, run a lookup in a
fresh session and confirm you get a `…/opinions/<id>` URL rather than a
`…/opinions?cit1=…` search URL:

```bash
python3 path/to/jetcite_tool.py lookup "2008 ND 144"
# → https://www.ndcourts.gov/supreme-court/opinions/114404
```

## Using jetcite from an MCP Server

Wrap the API in MCP tool definitions:

```python
from mcp.server.fastmcp import FastMCP
from jetcite import lookup, scan_text

mcp = FastMCP("jetcite")

@mcp.tool()
def citation_lookup(citation: str) -> dict:
    """Look up a legal citation and return its URL and metadata."""
    cite = lookup(citation)
    if cite:
        return cite.to_dict()
    return {"error": f"No match: {citation}"}

@mcp.tool()
def scan_document(text: str) -> list[dict]:
    """Scan text for all legal citations with URLs."""
    return [c.to_dict() for c in scan_text(text)]
```

## Citation Model

Each `Citation` object has:

| Field | Type | Description |
|-------|------|-------------|
| `raw_text` | `str` | Original matched text |
| `cite_type` | `CitationType` | `case`, `statute`, `constitution`, `court_rule`, `regulation` |
| `jurisdiction` | `str` | `"us"`, `"nd"`, `"oh"`, etc. |
| `normalized` | `str` | Canonical Bluebook form |
| `components` | `dict` | Parsed parts (volume, reporter, page, title, section, etc.) |
| `pinpoint` | `str \| None` | Page, paragraph, or subsection pinpoint (the first, when the citation lists several) |
| `pins` | `list[Pin]` | Every member of a pinpoint list on a case citation: `¶¶ 7, 12` or `477, 480`, each with its `value`, `kind` (`paragraph`/`page`), `position`, and `length` (batch mode; empty when there is only one pinpoint). A range such as `7-9` is one member |
| `sources` | `list[Source]` | Available URLs with name and verification status |
| `parallel_cites` | `list[str]` | Normalized forms of parallel citations (batch mode) |
| `suspected_parallel_cites` | `list[str]` | Cites the source appears to have meant as parallels but punctuated as separate authorities (batch mode; see note below) |
| `position` | `int` | Character offset in source text |
| `antecedent_name` | `str \| None` | Best-effort case name governing the cite, e.g. `"Boedecker v. St. Alexius Hospital"` (heuristic; `None` when no name is found — see note below) |
| `improper_parallel_pincite` | `bool` | ND style defect: this reporter cite is the parallel half of a ND public-domain pair *and* carries a page pin cite (batch mode; see note below) |

> **`suspected_parallel_cites`** records a pair jetcite declines to link. A semicolon is the Bluebook separator between *different* authorities, so `State v. Albertson, 20 N.D. 512; 128 N.W. 1122` is not treated as a parallel pair — but that sentence is the pre-1960 style, where a semicolon stood where modern form puts a comma, and the pair almost certainly is one. What the source wrote is preserved (`parallel_cites` stays empty, no sources are pooled, no case name is inherited) and what it apparently meant is recorded here. Measured over 2,500 opinions of the ND corpus, 7 of 11,224 candidate links crossed a semicolon: six genuine parallels (five of them pre-1960, one a typo in a 2024 opinion) and one joining two different cases. **The field is unfiltered and carries that false positive too — read it as an observation, never as a link.** The legacy dict surfaces it under the same name; `parallel_cite` and `preferred` are never derived from it.

> **`improper_parallel_pincite`** implements a rule from the North Dakota Supreme Court's supplement to the Redbook (`reference/nd-citation-style.md`): a full public-domain cite gives the North Western Reporter's **first page only**, because the ¶ is the pinpoint and appears in both sources. So `1997 ND 231, ¶ 10, 571 N.W.2d 358, 360` is improper and `…, 571 N.W.2d 358` is correct. The flag is deliberately scoped to ND pairs — other states' medium-neutral conventions are not jetcite's to assert — and is never raised for a pre-1997 ND cite (`512 N.W.2d 470, 477 (N.D. 1994)`), where the reporter pin cite *is* the correct form.
>
> **North Dakota Court of Appeals** cites normalize as `YYYY ND App N`, carry `components["court"] == "ND App"`, resolve through `citType=NDApp` on ndcourts.gov, and cache under `opin/NDApp/`. They share a year/number space with Supreme Court cites — `2005 ND 7` and `2005 ND App 7` are different cases — so never drop the `App` token.

> **`antecedent_name` is a heuristic**, unlike the deterministic fields above. It is recovered by looking back from the citation into the surrounding prose for a `X v. Y` / `In re X` caption, so the left boundary is inherently fuzzy. Treat it as a hint (useful for disambiguating a reporter page shared by more than one case), tolerate `None`, and prefer full `v.` captions over short-form matches. The standalone helper `extract_antecedent_name(text, position)` is also exported.

Each `Source` has:

| Field | Type | Description |
|-------|------|-------------|
| `name` | `str` | Source identifier (`"ndcourts"`, `"courtlistener"`, `"govinfo"`, etc.) |
| `url` | `str` | Generated URL |
| `verified` | `bool \| None` | `None` = not checked, `True`/`False` = HTTP result |

## Short Forms (`include_pin_cites`)

Off by default — `scan_text(text, include_pin_cites=True)` (CLI: `--pin-cites`)
adds Bluebook short forms, each linked to the full cite it refers to. Existing
consumers see byte-identical output without the flag.

| Field | Type | Description |
|-------|------|-------------|
| `is_pin_cite` | `bool` | This citation is a short form |
| `parent_normalized` | `str \| None` | The full cite it refers to; `None` when explicit pin syntax was found but no antecedent resolved (kept as a warning) |
| `pin_page` / `pin_paragraph` | `str \| None` | The pinpoint the short form carries |
| `components["shape"]` | `str` | `reporter_pin` (`512 F.3d at 363`), `name_pin` (`Harlow at 365`), `id` (`Id. at 78`), or `rule_pin` (`Rule 27(a)`) |
| `components["unparsed_antecedent"]` | `str` | Set on an `id` left unresolved because a source jetcite does not parse sits between it and the last authority: `brief` (`At. Br. 18, ¶ 28`), `record` (`R45:12`, `Doc. 45`), or `transcript` (`Tr. 45`). Also in the legacy dict as `unparsed_antecedent` |

Short forms inherit their parent's sources. Unresolvable bare names are dropped rather than guessed.

An `Id.` resolves to the nearest preceding authority, with four exclusions:
authorities inside quoted matter; authorities inside an explanatory
parenthetical — `(quoting ...)`, `(citing ...)` — per Bluebook rule 4.1; non-case
authorities when the `Id.` carries a page or `¶` pin; and any authority that
has a brief, record, or transcript cite between it and the `Id.` (unless the
`Id.` carries a `§` pin, which only a codified provision can answer).

**Rule short forms carry their attribution rung.** A bare `Rule 27(a)` names no
rule set, so jetcite attributes one by a ladder and records which rung fired in
`components["attribution"]`. Consumers should filter on it — the rungs are not
equally trustworthy:

| Rung | Evidence | Use |
|---|---|---|
| `trailing` | The set is named in the same citation — "Rule 27(a) of the North Dakota Rules of Appellate Procedure" | Nothing inferred |
| `sole_set` | The document's own full cites use this rule number under exactly one set | Document-internal, no corpus needed |
| `marker` | The nearest rule-set mention *anywhere* earlier, unlimited lookback | A guess about scope — in an opinion discussing two rule sets it is wrong often enough that it does not belong in a citation graph |

`cite_type` is `COURT_RULE` for rule short forms (unlike case short forms, which
stay `CASE`), so consumer cache loops treat them correctly. A rule short form
whose set is attributed but which no full cite in the document matches gets a
`parent_normalized` synthesized from set + number — and only when the
attribution is explicit or uncontradicted; a `marker` attribution that conflicts
with the document's own full cites is dropped instead.

## Fetching text

`jetcite --fetch "392 U.S. 1"` prints the text of the cited authority from its
online source; `jetcite.fetch.fetch_text(citation)` returns it in memory.
Nothing is written to disk. jetcite kept a local reference cache (`~/refs/`)
through 2.x; 3.0 removed it, along with `--refs-dir`, the `cache` subcommand,
the `refs_dir` argument of `scan_text` / `lookup` / `to_legacy_dict`, and the
`local_path`, `local_exists` and `preferred` fields of the legacy dict. For
North Dakota authority, use the ndlaw MCP server (`https://ndlaw.org/mcp`).

## Supported Citations

### Federal
- U.S. Constitution (articles, amendments)
- U.S. Code (U.S.C.)
- Code of Federal Regulations (C.F.R.)
- Public and Private Laws (`Pub. L. No. 111-148`; linked from the 104th Congress, 1995, on; earlier ones are recognized without a URL)
- Statutes at Large (`124 Stat. 119`; volume 1, 1789, on)
- Federal Register (`81 Fed. Reg. 31,376`, `81 FR 31376`; volume 1, 1936, on)
- Short forms and page pins for both paginated series: `124 Stat. at 242`, `81 Fed. Reg. at 31,380`, and `Id. at 31,380` after either (page pins elsewhere still refer only to cases)
- Federal rules (FRCP, FRCrP, FRE, FRAP, FRBP)
- All federal case reporters (U.S., S. Ct., F.3d/4th, F. Supp., L. Ed., B.R., etc.)

### State — Regional Reporters
- All seven West regional reporters (N.W.2d, A.3d, S.E.2d, So.3d, S.W.3d, N.E.3d, P.3d)
- State-specific reporters (Ariz., Cal., N.Y., Ohio St., Wash., Ill.)

### State — Medium-Neutral Citations
- 20 jurisdictions: AR, CO, GU, IL, ME, MP, MT, NC, ND, NH, NM, OH, OK, PA, PR, SD, UT, VT, WI, WY

### North Dakota (deep coverage)
- N.D.C.C. sections and chapters (with decimal titles like 12.1)
- N.D.A.C. sections and chapters
- N.D. Constitution
- N.D. Session Laws, reporter-style forms (`2019 N.D. Sess. Laws ch. 404`, `S.L. 2019, ch. 404`); cite type `session_law`
- All 21 ND court rule sets
- North Dakota Reports (N.D.) — volumes 1-79, 1890-1953
- Medium-neutral citations (1997-present)

### Arizona
- A.R.S. statutes (section-level deep links to azleg.gov, incl. decimal sections)
- A.A.C. administrative code (chapter-level PDF on apps.azsos.gov)
- Arizona Constitution (section-level, incl. Article 4 Parts)
- Court rules (recognized; linked to the official azcourts.gov rules index — no
  citation-derivable per-rule URL exists)
- Opinions via Pacific Reporter / Ariz. Reports → courtlistener.com

### Iowa
- Iowa Code (section-level deep links to legis.iowa.gov; chapter-only supported)
- Iowa Administrative Code (rule-level PDF on legis.iowa.gov)
- Iowa Court Rules (whole-chapter PDF on legis.iowa.gov)
- Iowa Constitution (official codified whole-document PDF)
- Opinions via N.W.2d → courtlistener.com

## URL Sources

| Source | URL | Used for |
|--------|-----|----------|
| ndcourts.gov | Direct opinion PDFs, rule links, reporter search | ND opinions, ND rules, NW/NW2d/NW3d lookup |
| ndlegis.gov | PDF links with named destinations | NDCC, NDAC |
| ndconst.org | Article/section URLs | ND Constitution |
| www.azleg.gov | Section and article/section pages | A.R.S., Ariz. Constitution |
| apps.azsos.gov | Chapter PDFs | A.A.C. |
| www.azcourts.gov | Rules index page | Arizona court rules |
| www.legis.iowa.gov | Section/rule/chapter PDFs | Iowa Code, Iowa Admin. Code, Iowa Court Rules, Iowa Constitution |
| govinfo.gov | Link-service URLs (USC sections; Public Law HTML and PDF; Statutes at Large and Federal Register PDFs opened at the cited page) | U.S. Code, Pub. L., Stat., Fed. Reg. |
| ecfr.gov | Current CFR section links | C.F.R. |
| constitution.congress.gov | Article and amendment pages (official, link-out) | U.S. Constitution |
| constitutioncenter.org | Article and amendment pages | U.S. Constitution |
| law.cornell.edu (LII) | Federal rule pages | FRCP, FRE, etc. |
| supreme.justia.com | Opinion pages | U.S. Reports |
| courtlistener.com | `/c/` citation redirect URLs | All case reporters (fallback) |
| ndlaw.org | `/cite/{citation}` resolver links (link-only, never fetched) | ND opinions, rules, NDCC, NDAC, Constitution, session laws; `link_url` under `prefer="ndlaw"` |

## Contributing

On a fresh clone, activate the local pre-push sensitive-content check:

```bash
git config --local core.hooksPath .githooks
```

It scans commits being pushed for likely ND court dockets, confidential-case
captions, and committed binaries. Bypass once with `git push --no-verify`.
