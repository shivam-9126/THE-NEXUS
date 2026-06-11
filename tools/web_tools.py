"""
web_tools.py — Web search and page fetching for NEXUS agent.
Uses DuckDuckGo for privacy-friendly web searches.
"""
import json


def web_search(query: str, max_results: int = 5) -> dict:
    """
    Search the web using DuckDuckGo and return formatted results.
    Returns titles, snippets, and URLs.
    """
    try:
        from duckduckgo_search import DDGS
        results = DDGS().text(query, max_results=max_results)
        formatted = []
        for r in results:
            formatted.append({
                "title": r.get("title", ""),
                "snippet": r.get("body", ""),
                "url": r.get("href", ""),
            })
        return {
            "query": query,
            "total_results": len(formatted),
            "results": formatted,
        }
    except Exception as e:
        # Fallback: use urllib to scrape DuckDuckGo HTML
        try:
            return _fallback_search(query, max_results)
        except Exception as e2:
            return {"error": f"Web search failed: {e} | fallback: {e2}", "query": query}


def _fallback_search(query: str, max_results: int = 5) -> dict:
    """Fallback search using DuckDuckGo HTML when the library fails."""
    import urllib.request, urllib.parse, re
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    
    results = []
    # Parse result blocks
    for match in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.+?)</a>.*?class="result__snippet"[^>]*>(.+?)</td>', html, re.DOTALL):
        if len(results) >= max_results:
            break
        url_raw = match.group(1)
        # DDG wraps URLs in a redirect
        actual = urllib.parse.unquote(url_raw.split("uddg=")[-1].split("&")[0]) if "uddg=" in url_raw else url_raw
        title = re.sub(r'<[^>]+>', '', match.group(2)).strip()
        snippet = re.sub(r'<[^>]+>', '', match.group(3)).strip()
        results.append({"title": title, "snippet": snippet, "url": actual})
    
    return {"query": query, "total_results": len(results), "results": results}


def web_fetch_page(url: str, max_chars: int = 4000) -> dict:
    """
    Fetch a web page and extract its text content.
    Strips HTML tags, scripts, styles. Returns clean text.
    """
    import urllib.request, re
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
        
        # Remove scripts, styles, nav, footer
        for tag in ["script", "style", "nav", "footer", "header", "noscript"]:
            raw = re.sub(rf'<{tag}[^>]*>.*?</{tag}>', '', raw, flags=re.DOTALL | re.IGNORECASE)
        
        # Strip all HTML tags
        text = re.sub(r'<[^>]+>', ' ', raw)
        # Collapse whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        # Decode HTML entities
        import html
        text = html.unescape(text)
        
        if len(text) > max_chars:
            text = text[:max_chars] + "... [truncated]"
        
        return {"url": url, "length": len(text), "content": text}
    except Exception as e:
        return {"error": f"Failed to fetch {url}: {e}"}
