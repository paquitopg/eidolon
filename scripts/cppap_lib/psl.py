"""Public Suffix List — implémentation locale de l'algorithme de publicsuffix.org.

Aucun accès réseau : la liste est lue depuis un fichier figé (data/reference/psl/<commit>/).
Les règles sont converties en ASCII (punycode) ; les hostnames doivent l'être aussi.
"""
from __future__ import annotations

from pathlib import Path

import idna


def _label_to_ascii(label: str) -> str:
    if label == "*" or label.isascii():
        return label.lower()
    try:
        return idna.encode(label, uts46=True).decode("ascii")
    except idna.IDNAError:
        return label.encode("idna").decode("ascii")  # repli IDNA 2003 pour quelques règles anciennes


class PublicSuffixList:
    def __init__(self, path: str | Path):
        self.rules: dict[str, str] = {}       # règle normale -> section
        self.wildcards: dict[str, str] = {}   # parent de "*.parent" -> section
        self.exceptions: dict[str, str] = {}  # règle "!x" (sans !) -> section
        section = None
        for raw in Path(path).read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if "===BEGIN ICANN DOMAINS===" in line:
                section = "icann"
            elif "===BEGIN PRIVATE DOMAINS===" in line:
                section = "private"
            if not line or line.startswith("//"):
                continue
            rule = line.split()[0]
            exc = rule.startswith("!")
            rule = rule.lstrip("!")
            ascii_rule = ".".join(_label_to_ascii(l) for l in rule.split("."))
            if exc:
                self.exceptions[ascii_rule] = section
            elif ascii_rule.startswith("*."):
                self.wildcards[ascii_rule[2:]] = section
            else:
                self.rules[ascii_rule] = section

    def public_suffix(self, host: str) -> tuple[str, str | None]:
        """Retourne (suffixe public, section) ; section=None si seule la règle par défaut « * » s'applique."""
        labels = host.lower().split(".")
        n = len(labels)
        for i in range(n):
            cand = ".".join(labels[i:])
            if cand in self.exceptions:
                return ".".join(labels[i + 1:]), self.exceptions[cand]
        for i in range(n):  # du plus long au plus court
            cand = ".".join(labels[i:])
            if cand in self.rules:
                return cand, self.rules[cand]
            parent = ".".join(labels[i + 1:])
            if parent and parent in self.wildcards:
                return cand, self.wildcards[parent]
        return labels[-1], None

    def registrable_domain(self, host: str) -> str | None:
        host = host.lower()
        if not host or host.startswith(".") or ".." in host:
            return None
        suffix, _ = self.public_suffix(host)
        if host == suffix:
            return None
        n = suffix.count(".") + 2
        return ".".join(host.split(".")[-n:])
