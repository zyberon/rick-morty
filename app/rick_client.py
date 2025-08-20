import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import settings
import asyncio

class RickClient:
    def __init__(self):
        self.base = settings.RICK_API_BASE
        self._client = httpx.AsyncClient(timeout=30)

    async def close(self):
        await self._client.aclose()


    #Just applying retries in the external API
    @retry(stop=stop_after_attempt(settings.MAX_RETRIES), wait=wait_exponential(multiplier=0.5, max=10),
           retry=retry_if_exception_type((httpx.HTTPError, asyncio.TimeoutError)))  
    async def _get(self, url, params=None):
        resp = await self._client.get(url, params=params)
        if resp.status_code == 429:
            ra = resp.headers.get("Retry-After")
            wait_time = int(ra) if ra and ra.isdigit() else 5
            await asyncio.sleep(wait_time)
            raise httpx.HTTPError("Rate limited, retrying")
        resp.raise_for_status()
        return resp.json()

    async def fetch_page(self, page_num: int) -> list[dict]:
            url = f"{self.base}/character"
            params = {"species": "Human", "status": "Alive", "page": page_num}
            data = await self._get(url, params=params)
            return [
                c for c in data.get("results", [])
                if c.get("origin", {}).get("name", "").startswith("Earth")
            ]

    async def get_total_pages(self) -> int:
        url = f"{self.base}/character"
        params = {"species": "Human", "status": "Alive", "page": 1}
        data = await self._get(url, params=params)
        return data.get("info", {}).get("pages", 1)


    async def sem_fetch(self, page_num, sem: asyncio.Semaphore):
        async with sem:
            return await self.fetch_page(page_num)
        
    async def fetch_all_pages(self, total_pages: int, concurrency_limit: int) -> list[dict]:
        sem = asyncio.Semaphore(concurrency_limit)
     
        tasks = [self.sem_fetch(p,sem) for p in range(2, total_pages + 1)]
        pages = await asyncio.gather(*tasks)
        return [char for page in pages for char in page]

    async def fetch_human_alive_earth(self) -> list[dict]:
        total_pages = await self.get_total_pages()

        first_page_chars = await self.fetch_page(1)

        other_chars = []
        if total_pages > 1:
            other_chars = await self.fetch_all_pages(total_pages, concurrency_limit=8)

        return first_page_chars + other_chars