"""
JD Auto-Fetcher Module
Extracts job descriptions from URLs (LinkedIn, Indeed, Naukri, etc.)
"""

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


class JDFetcher:
    """
    Fetches and parses job descriptions from various job board URLs
    with SSRF, timeout, redirect, and response-size protections.
    """

    REQUEST_TIMEOUT_SECONDS = 10
    MAX_REDIRECTS = 3
    MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB
    ALLOWED_SCHEMES = {"http", "https"}

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }

    @classmethod
    def _validate_public_url(cls, url: str) -> str:
        """Validate scheme and ensure hostname does not resolve to private/internal IPs."""
        parsed = urlparse(url)
        if parsed.scheme.lower() not in cls.ALLOWED_SCHEMES:
            raise ValueError("Only HTTP and HTTPS URLs are allowed.")
        if not parsed.hostname:
            raise ValueError("Invalid URL: missing hostname.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not allowed.")

        hostname = parsed.hostname.strip("[]")
        if hostname.lower() in {"localhost", "localhost.localdomain"}:
            raise ValueError("Access to local/internal hosts is not allowed.")

        try:
            addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError("Could not resolve target hostname.") from exc

        if not addr_info:
            raise ValueError("Could not resolve target hostname.")

        for entry in addr_info:
            ip_str = entry[4][0].split("%")[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_private
                or ip_obj.is_loopback
                or ip_obj.is_link_local
                or ip_obj.is_multicast
                or ip_obj.is_reserved
                or ip_obj.is_unspecified
            ):
                raise ValueError("Access to private or internal network addresses is not allowed.")

        return url

    def _safe_get(self, url: str) -> requests.Response:
        """Perform an HTTP GET with SSRF validation on every redirect hop and bounded body size."""
        current_url = self._validate_public_url(url)

        for _ in range(self.MAX_REDIRECTS + 1):
            response = requests.get(
                current_url,
                headers=self.HEADERS,
                timeout=self.REQUEST_TIMEOUT_SECONDS,
                allow_redirects=False,
                stream=True,
            )
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise ValueError("Redirect response missing Location header.")
                current_url = self._validate_public_url(urljoin(current_url, location))
                continue

            chunks = []
            total_bytes = 0
            try:
                for chunk in response.iter_content(chunk_size=16384):
                    if not chunk:
                        continue
                    total_bytes += len(chunk)
                    if total_bytes > self.MAX_RESPONSE_BYTES:
                        raise ValueError("Target page exceeded maximum allowed size.")
                    chunks.append(chunk)
            finally:
                response.close()

            response._content = b"".join(chunks)
            return response

        raise ValueError("Too many redirects while fetching job description.")

    @staticmethod
    def identify_platform(url: str) -> str:
        """Identify the job platform from the URL."""
        hostname = (urlparse(url).hostname or "").lower()
        if hostname == "linkedin.com" or hostname.endswith(".linkedin.com"):
            return "LinkedIn"
        elif hostname == "indeed.com" or hostname.endswith(".indeed.com") or ".indeed.co." in hostname:
            return "Indeed"
        elif hostname == "naukri.com" or hostname.endswith(".naukri.com"):
            return "Naukri"
        elif hostname == "glassdoor.com" or hostname.endswith(".glassdoor.com"):
            return "Glassdoor"
        else:
            return "Generic"

    def fetch_from_url(self, url: str) -> str:
        """
        Main method to fetch JD text from a URL.
        """
        if not url or not url.strip():
            return ""

        url = url.strip()
        if "://" not in url:
            url = "https://" + url

        self._validate_public_url(url)
        platform = self.identify_platform(url)

        # Warning for LinkedIn Profiles (common user error)
        if platform == "LinkedIn" and "/in/" in url:
            raise ValueError("You entered a LinkedIn Profile URL, not a Job Posting URL. Please use a Job URL, for example: https://www.linkedin.com/jobs/view/...")

        try:
            if platform == "LinkedIn":
                return self._scrape_linkedin(url)
            elif platform == "Indeed":
                return self._scrape_indeed(url)
            else:
                return self._scrape_generic(url)
        except ValueError:
            raise
        except Exception as e:
            if "999" in str(e):
                raise Exception("LinkedIn blocked the request (Status 999). This is common with automated tools. Please copy and paste the text manually.")
            raise Exception(f"Error fetching JD from {platform}.")

    def _scrape_linkedin(self, url: str) -> str:
        """
        Scrape public LinkedIn job posting.
        """
        response = self._safe_get(url)
        if response.status_code != 200:
            raise Exception(f"Status code {response.status_code}")

        soup = BeautifulSoup(response.text, 'html.parser')

        selectors = [
            'div.description__text',
            'div.show-more-less-html__markup',
            'div.job-description'
        ]

        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                return self._clean_html(element.get_text(separator="\n"))

        main = soup.find('main')
        if main:
            return self._clean_html(main.get_text(separator="\n"))

        return ""

    def _scrape_indeed(self, url: str) -> str:
        """Scrape Indeed job posting."""
        response = self._safe_get(url)
        if response.status_code != 200:
            raise Exception(f"Status code {response.status_code}")
        soup = BeautifulSoup(response.text, 'html.parser')

        element = soup.find(id="jobDescriptionText")
        if element:
            return self._clean_html(element.get_text(separator="\n"))

        return ""

    def _scrape_generic(self, url: str) -> str:
        """Generic fallback scraper for other sites."""
        response = self._safe_get(url)
        if response.status_code != 200:
            raise Exception(f"Status code {response.status_code}")
        soup = BeautifulSoup(response.text, 'html.parser')

        for script in soup(["script", "style", "nav", "footer", "header"]):
            script.decompose()

        text = soup.get_text(separator="\n")
        return self._clean_html(text)

    def _clean_html(self, text: str) -> str:
        """Clean up extracted text."""
        # Break into lines and remove leading and trailing space on each
        lines = (line.strip() for line in text.splitlines())
        # Break multi-headlines into a line each
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        # Drop blank lines
        text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return text

# Initialize global instance
jd_fetcher = JDFetcher()
