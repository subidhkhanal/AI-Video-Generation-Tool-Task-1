import os
import requests
from dotenv import load_dotenv

load_dotenv()

NEWSAPI_KEY = os.getenv("NEWSAPI_KEY")
BASE_URL = "https://newsapi.org/v2"


def fetch_trending_news(category: str = None, query: str = None, count: int = 10) -> list[dict]:
    """
    Fetches trending news articles.
    Use category OR query, not both.

    Returns list of article dicts:
    {
        "title": str,
        "description": str,
        "source": str,
        "published_at": str,
        "url": str,
        "image_url": str or None,
        "content": str or None
    }

    Returns empty list on API failure with error logged.
    """
    if not NEWSAPI_KEY:
        print("Error: NEWSAPI_KEY not set in environment variables.")
        return []

    try:
        if query:
            url = f"{BASE_URL}/everything"
            params = {
                "q": query,
                "sortBy": "publishedAt",
                "language": "en",
                "pageSize": count,
                "apiKey": NEWSAPI_KEY,
            }
        else:
            url = f"{BASE_URL}/top-headlines"
            params = {
                "country": "us",
                "pageSize": count,
                "apiKey": NEWSAPI_KEY,
            }
            if category:
                params["category"] = category

        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "ok":
            print(f"NewsAPI error: {data.get('message', 'Unknown error')}")
            return []

        articles = []
        for article in data.get("articles", []):
            title = article.get("title", "")
            if not title or title == "[Removed]":
                continue

            articles.append({
                "title": title,
                "description": article.get("description") or "",
                "source": article.get("source", {}).get("name", "Unknown"),
                "published_at": article.get("publishedAt", ""),
                "url": article.get("url", ""),
                "image_url": article.get("urlToImage"),
                "content": article.get("content"),
            })

        return articles

    except Exception as e:
        print(f"Error fetching news: {e}")
        return []
