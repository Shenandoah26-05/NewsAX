"""Each source module has fetch(query, since) that returns a list of Documents."""
from dataclasses import dataclass
from datetime import datetime


@dataclass
class Document:
    url: str
    title: str
    text: str
    source: str
    published: datetime  # timezone-aware
