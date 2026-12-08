"""Command-line entry points for the Aurora Gradio application."""
from __future__ import annotations

import os


def main() -> None:
    """Launch the local Gradio interface after package installation."""
    from app import AURORA_CSS, MAX_UPLOAD_MB, demo

    demo.queue(default_concurrency_limit=2).launch(
        server_name=os.getenv("AURORA_SERVER_NAME", "127.0.0.1"),
        server_port=int(os.getenv("PORT", "7860")),
        max_file_size=f"{MAX_UPLOAD_MB}mb",
        theme=None,
        css=AURORA_CSS,
        analytics_enabled=False,
    )


if __name__ == "__main__":
    main()
