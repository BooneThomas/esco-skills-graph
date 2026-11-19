"""
Shared helper for full-text (Lucene) search, used by skill and occupation search.
"""

import re

# Characters with a special meaning in Lucene query syntax (used by full-text indexes).
_LUCENE_SPECIAL = re.compile(r'([+\-!(){}\[\]^"~*?:\\/&|])')


def build_fulltext_query(text: str) -> str:
    """Turn user input into a safe Lucene query for prefix search.

    Every word is escaped (so "c++" or "(" cannot break the query) and matched either
    exactly or as a prefix: "pyth prog" -> "(pyth OR pyth*) AND (prog OR prog*)".
    The exact term scores higher than the prefix, so exact word matches rank first.
    """
    terms = [_LUCENE_SPECIAL.sub(r"\\\1", word.lower()) for word in text.split()]
    return " AND ".join(f"({term} OR {term}*)" for term in terms)
