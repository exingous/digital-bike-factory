"""Open the Rust test page in the browser. Run it with `make rust-page`, which builds it first."""

import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class NeverCached(SimpleHTTPRequestHandler):
    """Browsers keep files they have seen; this page must always show the latest Rust."""

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


# Port 0: the system picks a free one.
handler = partial(NeverCached, directory=str(Path(__file__).parent))
with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Rust test page: {url}  (Ctrl+C to stop)", flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
