import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# One process, so all threads share the in-memory cache. See decision 14 in docs/decisions.md.
workers = 1
worker_class = "gthread"
threads = 8

timeout = 60
accesslog = "-"
