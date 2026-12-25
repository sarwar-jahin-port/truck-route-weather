import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# One process, so all threads share the in-memory cache. See decision 14 in docs/decisions.md.
workers = 1
worker_class = "gthread"
threads = 8

timeout = 60
accesslog = "-"
# Leaves out the query, because a place search contains a location.
access_log_format = "%(m)s %(U)s %(s)s %(B)s bytes %(M)s ms"

# The admin socket is not used, and the container user has no home folder for it.
control_socket_disable = True
