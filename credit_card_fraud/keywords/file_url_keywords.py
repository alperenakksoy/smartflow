"""
file_url_keywords.py
=====================
Turns a filesystem path into a browser-loadable file:// URL, portable
across machines and OSes.

Replaces the previous approach of hardcoding an absolute path like
file:///C:/Users/yinmi/Credit%20card%20fraud%20Rpa/bank_portal.html in
each .robot file, which only worked on the one machine that path came
from.
"""

from pathlib import Path
from robot.api.deco import keyword


@keyword("Get Local File Url")
def get_local_file_url(path: str) -> str:
    """Resolve ``path`` (absolute or relative) and return its file:// URL."""
    return Path(path).resolve().as_uri()