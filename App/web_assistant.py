"""
Web Assistant & Downloader for Friday (Dynamic Island)
Handles real-time internet search, weather forecasts, question answering,
and file downloads directly to the Downloads folder.
Zero API keys needed, 100% free, running locally on Windows.
"""
import os
import re
import time
import urllib.request
import urllib.parse
import json
import ssl
import html
import threading
from typing import Callable, Optional, Tuple

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

class WebAssistant:
    def __init__(self):
        self.downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        if not os.path.exists(self.downloads_dir):
            os.makedirs(self.downloads_dir, exist_ok=True)

    def _open_url_resilient(self, req: urllib.request.Request, timeout=4.0):
        """Attempts standard SSL open, falling back to unverified context if SSL handshake fails."""
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except ssl.SSLError:
            ctx = ssl._create_unverified_context()
            return urllib.request.urlopen(req, timeout=timeout, context=ctx)

    def _get_weather(self, city: str) -> Tuple[bool, str, str]:
        """Free Open-Meteo weather report (no API key required)."""
        try:
            clean_city = re.sub(r"^(?:in|for|at)\s+", "", city.strip(), flags=re.I).strip()
            if not clean_city:
                clean_city = "New York"
            geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(clean_city)}&count=1&language=en&format=json"
            req = urllib.request.Request(geo_url, headers={"User-Agent": USER_AGENT})
            with self._open_url_resilient(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                results = data.get("results", [])
                if not results:
                    return False, "", ""
                lat = results[0]["latitude"]
                lon = results[0]["longitude"]
                name = results[0]["name"]
                country = results[0].get("country", "")

            w_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
            req2 = urllib.request.Request(w_url, headers={"User-Agent": USER_AGENT})
            with self._open_url_resilient(req2, timeout=3.5) as resp2:
                wdata = json.loads(resp2.read().decode("utf-8"))
                cw = wdata.get("current_weather", {})
                temp_c = cw.get("temperature")
                temp_f = round((temp_c * 9/5) + 32, 1) if temp_c is not None else None
                wind = cw.get("windspeed")
                ans = f"In {name}, {country}, the current temperature is {temp_c}°C ({temp_f}°F) with wind speeds of {wind} km/h."
                return True, ans, f"https://www.google.com/search?q=weather+{urllib.parse.quote(name)}"
        except Exception:
            return False, "", ""

    def search_internet(self, query: str) -> Tuple[bool, str, str]:
        """
        Performs web search and returns a concise answer suitable
        for display on the Dynamic Island and TTS voice reading.
        Returns (success: bool, clean_summary: str, source_url: str).
        """
        raw_q = query.strip()
        lower_q = raw_q.lower()

        # Check for weather queries
        weather_match = re.search(r"(?:weather|forecast|temperature)(?:\s+(?:in|for|at|today in))?\s+([a-zA-Z\s]+)", lower_q)
        if weather_match and weather_match.group(1).strip():
            city = weather_match.group(1).strip()
            ok, w_ans, w_url = self._get_weather(city)
            if ok:
                return True, w_ans, w_url

        # Clean conversational search prefixes
        clean_q = re.sub(
            r"^(?:search\s+the\s+web\s+for|search\s+web\s+for|search\s+the\s+internet\s+for|search\s+internet\s+for|search\s+for|search|google|look\s+up|find\s+on\s+web|find\s+out\s+about|find\s+out|browse\s+for|who\s+is|who\s+was|who\s+are|what\s+is|what\s+was|what\s+are|where\s+is|when\s+is|why\s+is|how\s+does|how\s+do|how\s+to|tell\s+me\s+about|explain|define)\s+",
            "",
            raw_q,
            flags=re.I
        ).strip()
        if not clean_q:
            clean_q = raw_q

        def _clean_summary(text: str) -> str:
            # Strip HTML tags
            t = re.sub(r'<[^>]+>', '', text)
            # Strip Wikipedia citation brackets like [1], [2], [citation needed]
            t = re.sub(r'\[\d+\]', '', t)
            t = re.sub(r'\[.*?\]', '', t)
            # Strip phonetic parentheticals like (/ˈaɪnstaɪn/ EYE-n-styne)
            t = re.sub(r'\([^)]*[/ˈˌ][^)]*\)', '', t)
            t = re.sub(r'\s+', ' ', t).strip()
            # Extract only the first sentence
            match = re.search(r'^(.*?[.!?])(?:\s+|$)', t)
            if match:
                res = match.group(1).strip()
            else:
                res = t
            if len(res) > 130:
                res = res[:127].rsplit(' ', 1)[0] + '...'
            return res

        # 1. Wikipedia OpenSearch + Direct Page Summary (Fastest & most accurate)
        try:
            open_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={urllib.parse.quote(clean_q)}&limit=3&namespace=0&format=json"
            req = urllib.request.Request(open_url, headers={"User-Agent": USER_AGENT})
            with self._open_url_resilient(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data and len(data) > 1 and data[1]:
                    top_title = data[1][0]
                    sum_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(top_title.replace(' ', '_'))}"
                    req2 = urllib.request.Request(sum_url, headers={"User-Agent": USER_AGENT})
                    with self._open_url_resilient(req2, timeout=3.5) as resp2:
                        data2 = json.loads(resp2.read().decode("utf-8"))
                        ext = data2.get("extract")
                        if ext and len(ext) > 20:
                            content_url = data2.get("content_urls", {}).get("desktop", {}).get("page") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(top_title)}"
                            return True, _clean_summary(ext), content_url
        except Exception:
            pass

        # 2. Wikipedia Full-text Search
        try:
            search_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(clean_q)}&utf8=&format=json&srlimit=1"
            req = urllib.request.Request(search_url, headers={"User-Agent": USER_AGENT})
            with self._open_url_resilient(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                res = data.get("query", {}).get("search", [])
                if res:
                    title = res[0]["title"]
                    sum_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title.replace(' ', '_'))}"
                    req2 = urllib.request.Request(sum_url, headers={"User-Agent": USER_AGENT})
                    with self._open_url_resilient(req2, timeout=3.5) as resp2:
                        data2 = json.loads(resp2.read().decode("utf-8"))
                        ext = data2.get("extract")
                        if ext and len(ext) > 20:
                            return True, _clean_summary(ext), f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title)}"
                    snip = html.unescape(res[0].get("snippet", "")).strip()
                    if snip:
                        return True, _clean_summary(snip), f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title)}"
        except Exception:
            pass

        # 3. DuckDuckGo Instant Answer API
        try:
            enc_q = urllib.parse.quote_plus(clean_q)
            api_url = f"https://api.duckduckgo.com/?q={enc_q}&format=json&no_html=1&skip_disambig=1"
            req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
            with self._open_url_resilient(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                abstract = data.get("AbstractText") or data.get("Abstract")
                if abstract and len(abstract) > 20:
                    source_url = data.get("AbstractURL") or f"https://duckduckgo.com/?q={enc_q}"
                    return True, _clean_summary(abstract), source_url
        except Exception:
            pass

        # 4. Fallback search link
        search_url = f"https://www.google.com/search?q={urllib.parse.quote_plus(clean_q)}"
        return True, f"Here is what I found for '{clean_q}', Sir.", search_url

    def download_file_async(
        self,
        url: str,
        on_progress: Optional[Callable[[float, int, int], None]] = None,
        on_complete: Optional[Callable[[bool, str, str], None]] = None
    ):
        """
        Downloads a file from a URL asynchronously with live progress reports.
        Saves directly to user's ~/Downloads directory.
        """
        def _bg_download():
            try:
                clean_url = url.strip()
                if not clean_url.startswith("http://") and not clean_url.startswith("https://"):
                    clean_url = "https://" + clean_url

                req = urllib.request.Request(clean_url, headers={"User-Agent": USER_AGENT})
                with self._open_url_resilient(req, timeout=12.0) as resp:
                    filename = "downloaded_file"
                    cd = resp.headers.get("Content-Disposition")
                    if cd and "filename=" in cd:
                        m = re.search(r'filename=["\']?([^"\';]+)["\']?', cd)
                        if m:
                            filename = m.group(1).strip()
                    else:
                        path_part = urllib.parse.urlparse(clean_url).path
                        base = os.path.basename(path_part)
                        if base and "." in base:
                            filename = base

                    clean_fname = re.sub(r'[\\/*?:"<>|]', "", filename)
                    if not clean_fname:
                        clean_fname = f"download_{int(time.time())}.dat"

                    dest_path = os.path.join(self.downloads_dir, clean_fname)

                    base, ext = os.path.splitext(dest_path)
                    counter = 1
                    while os.path.exists(dest_path):
                        dest_path = f"{base}_{counter}{ext}"
                        counter += 1

                    total_size = int(resp.headers.get("Content-Length", 0))
                    downloaded = 0
                    chunk_size = 64 * 1024

                    with open(dest_path, "wb") as f:
                        while True:
                            chunk = resp.read(chunk_size)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if on_progress:
                                prog = (downloaded / total_size) if total_size > 0 else 0.5
                                on_progress(min(1.0, prog), downloaded, total_size)

                    if on_complete:
                        on_complete(True, dest_path, f"Saved to {os.path.basename(dest_path)}")
            except Exception as e:
                if on_complete:
                    on_complete(False, "", str(e))

        threading.Thread(target=_bg_download, daemon=True).start()

web_assistant = WebAssistant()
