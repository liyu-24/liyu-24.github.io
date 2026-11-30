#!/usr/bin/env python3
"""
Fetch citation counts from Google Scholar Author Profile via SerpApi and update index.html.

This script fetches the author's profile, extracts the citations for each paper,
and updates the corresponding `<span class="citation-badge">` elements.

Usage:
    SERPAPI_KEY=your_key python scripts/update_citations.py
"""

import os
import sys
from pathlib import Path
from bs4 import BeautifulSoup
from serpapi import GoogleSearch

# Path to the HTML file (relative to the repo root)
HTML_PATH = Path(__file__).parent.parent / "index.html"

# Mapping: span id  ->  substring of paper title to match from the profile
# We use lowercase substrings to make matching robust against minor formatting differences
PAPERS = {
    "cite-agentexpt": "agentexpt: automating ai experiment design",
    "cite-agentswift": "agentswift",
    "cite-agentsquare": "agentsquare",
    "cite-largereasoningmodels": "large reasoning models",
    "cite-autosota": "autosota",
    "cite-synergy": "synergy-of-thoughts",
    "cite-agentsociety": "agentsociety challenge",
    "cite-omniscientist": "omniscientist",
    "cite-aiagentbehavioral": "ai agent behavioral science",
}

AUTHOR_ID = "Ba-L9PYAAAAJ"

# Span showing the author's total citation count next to the Google Scholar link
TOTAL_SPAN_ID = "cite-total"


def fetch_author_citations(api_key: str) -> tuple[dict[str, int], int | None]:
    """Fetch the author profile using SerpApi; return per-paper citations and the total citation count."""
    params = {
        "engine": "google_scholar_author",
        "author_id": AUTHOR_ID,
        "api_key": api_key,
        "hl": "en"
    }

    print(f"Fetching Google Scholar profile for author_id: {AUTHOR_ID}...")
    search = GoogleSearch(params)
    results = search.get_dict()

    if "error" in results:
        print(f"  [ERROR] SerpApi returned an error: {results['error']}")
        sys.exit(1)

    articles = results.get("articles", [])
    print(f"  [OK] Fetched {len(articles)} articles from profile.")
    
    citation_map = {}
    for article in articles:
        title = article.get("title", "")
        # cited_by is a dictionary like {"value": 15, "link": "..."}
        citations = article.get("cited_by", {}).get("value", 0)
        citation_map[title] = citations

    # cited_by.table looks like [{"citations": {"all": 1045, ...}}, {"h_index": ...}, ...]
    total_citations = None
    for row in results.get("cited_by", {}).get("table", []):
        if "citations" in row:
            total_citations = row["citations"].get("all")
            break
    print(f"  [OK] Total citations: {total_citations}")

    return citation_map, total_citations


def update_html(author_citations: dict[str, int], total_citations: int | None) -> bool:
    """
    Rewrite HTML_PATH with updated citation badges.
    Returns True if any change was made.
    """
    html = HTML_PATH.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    changed = False

    # Match predefined papers with the fetched profile data
    for span_id, title_substring in PAPERS.items():
        span = soup.find("span", id=span_id)
        if span is None:
            print(f"  [WARN] <span id='{span_id}'> not found in HTML.")
            continue

        # Find the matching paper in the author_citations dictionary
        matched_count = None
        matched_title = None
        for fetched_title, count in author_citations.items():
            if title_substring.lower() in fetched_title.lower():
                matched_count = count
                matched_title = fetched_title
                break
        
        if matched_count is None:
            print(f"  [WARN] Paper matching '{title_substring}' not found in fetched profile.")
            continue

        print(f"  [HTML] Updating '{matched_title[:50]}...' -> {matched_count} citations")
        
        # Link to the paper's citations on Google Scholar if it has citations, 
        # otherwise link to the author's profile
        if matched_count > 0:
            scholar_url = f"https://scholar.google.com/scholar?cites=&q={matched_title.replace(' ', '+')}"
        else:
            scholar_url = f"https://scholar.google.com/citations?user={AUTHOR_ID}"

        new_text = f"Cited by {matched_count}"

        # Rebuild the inner anchor
        a_tag = soup.new_tag("a", href=scholar_url, target="_blank")
        a_tag.string = new_text

        # Check if anything changed
        existing_a = span.find("a")
        if existing_a and existing_a.get_text(strip=True) == new_text:
            continue

        span.clear()
        span.append(a_tag)
        changed = True
        print(f"    -> Changed #{span_id} to '{new_text}'")

    total_span = soup.find("span", id=TOTAL_SPAN_ID)
    if total_span is None:
        print(f"  [WARN] <span id='{TOTAL_SPAN_ID}'> not found in HTML.")
    elif total_citations is None:
        print("  [WARN] Total citation count not found in fetched profile.")
    else:
        new_text = f"Citations: {total_citations}"
        existing_a = total_span.find("a")
        if not (existing_a and existing_a.get_text(strip=True) == new_text):
            a_tag = soup.new_tag("a", href=f"https://scholar.google.com/citations?user={AUTHOR_ID}", target="_blank")
            a_tag.string = new_text
            total_span.clear()
            total_span.append(a_tag)
            changed = True
            print(f"    -> Changed #{TOTAL_SPAN_ID} to '{new_text}'")

    if changed:
        HTML_PATH.write_text(str(soup), encoding="utf-8")
        print(f"\nSaved updated HTML to {HTML_PATH}")
    else:
        print("\nNo citation counts changed; HTML not modified.")

    return changed


def main() -> None:
    api_key = os.environ.get("SERPAPI_KEY")
    if not api_key:
        print("Error: SERPAPI_KEY environment variable is not set.")
        sys.exit(1)

    print("=== Updating citation counts via SerpApi ===\n")
    
    author_citations, total_citations = fetch_author_citations(api_key)
    
    print("\n=== Updating HTML ===\n")
    update_html(author_citations, total_citations)
    print("\nDone.")


if __name__ == "__main__":
    main()
