"""AgriVyaan standalone analysis engine.

Runs from the command line (``python -m engine.cli ...``) without touching the
FastAPI app, the Flutter app or the web app. Offline first: analysis and the
HTML report never need the network. Online data is fetched in a separate step
(``fetch-online``) and cached locally.
"""

__version__ = "1.0.0"
