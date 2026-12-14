import threading
import time
import webbrowser
from app import app


def _open_browser(url: str) -> None:
    time.sleep(1.2)
    print(f"\n[+] Browser-এ ড্যাশবোর্ড খোলা হচ্ছে: {url}")
    webbrowser.open(url)


if __name__ == "__main__":
    import uvicorn
    from campusshield.config.settings import settings

    target_url = f"http://{settings.api.host}:{settings.api.port}"
    threading.Thread(target=_open_browser, args=(target_url,), daemon=True).start()

    print(f"\n{'='*60}")
    print(f" Dekhbal.ai — Security Command Center")
    print(f" Backend & React Dashboard: {target_url}")
    print(f" Swagger API Docs:          {target_url}/docs")
    print(f"{'='*60}\n")

    uvicorn.run(
        "app:app",
        host=settings.api.host,
        port=settings.api.port,
        reload=True,
    )
