import json
import os
import urllib.parse
import urllib.request

ENABLE_WEB_TOOL = os.environ.get("ENABLE_WEB_TOOL", "true").lower() == "true"


def fetch_url(url: str) -> str:
    """Busca o texto bruto de uma URL HTTP/HTTPS pública (sem JS)."""
    if not ENABLE_WEB_TOOL:
        return "Ferramenta web desativada neste ambiente."
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return "URL inválida: use apenas http ou https."
    req = urllib.request.Request(url, headers={"User-Agent": "AriaBot/0.3"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read(120_000).decode("utf-8", errors="replace")
    return raw[:2500]


def _fetch_browserless(url: str) -> str:
    api_url = os.environ.get("BROWSERLESS_URL")
    token = os.environ.get("BROWSERLESS_TOKEN")
    if not api_url or not token:
        raise RuntimeError("Browserless não configurado")

    endpoint = f"{api_url.rstrip('/')}?token={urllib.parse.quote(token)}"
    body = json.dumps({"url": url}).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "AriaBrowserTool/0.3"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        html = resp.read(250_000).decode("utf-8", errors="replace")
    if len(html.strip()) < 200:
        raise RuntimeError("Resposta muito curta/vazia no Browserless")
    return html


def _fetch_scrapingbee(url: str) -> str:
    api_url = os.environ.get("SCRAPINGBEE_URL", "https://app.scrapingbee.com/api/v1/")
    api_key = os.environ.get("SCRAPINGBEE_API_KEY")
    if not api_key:
        raise RuntimeError("ScrapingBee não configurado")

    params = urllib.parse.urlencode({
        "api_key": api_key,
        "url": url,
        "render_js": "true",
    })
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}?{params}",
        headers={"User-Agent": "AriaBrowserTool/0.3"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read(250_000).decode("utf-8", errors="replace")


def browser_fetch(url: str) -> str:
    """Renderiza uma página via Browserless com fallback automático para ScrapingBee."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return "URL inválida: use apenas http ou https."

    errors: list[str] = []

    try:
        html = _fetch_browserless(url)
        return f"[fonte: browserless]\n{html[:3000]}"
    except Exception as exc:
        errors.append(f"browserless: {exc}")

    try:
        html = _fetch_scrapingbee(url)
        return f"[fonte: scrapingbee-fallback]\n{html[:3000]}"
    except Exception as exc:
        errors.append(f"scrapingbee: {exc}")

    return "Falha em ambos os provedores de navegador (" + " | ".join(errors) + ")."