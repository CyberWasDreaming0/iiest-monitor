import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Source:
    name: str
    type: str
    url: str
    category: str = "Other"
    require_match: bool = False
    relevance: str | None = None
    include: str | None = None
    exclude: str | None = None


@dataclass
class Config:
    sources: list[Source]
    primary: list[str] = field(default_factory=list)
    secondary: list[str] = field(default_factory=list)


def load(path: Path = ROOT / "sources.toml") -> Config:
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    kw = raw.get("keywords", {})
    sources = [Source(**s) for s in raw.get("source", [])]
    for s in sources:
        if s.type not in {"rss", "reddit", "links"}:
            raise ValueError(f"{s.name}: unknown source type {s.type!r}")
    return Config(sources, kw.get("primary", []), kw.get("secondary", []))
