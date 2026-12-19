
import pytest
from pydantic import ValidationError

from backend.db.repositories.article_aids import numericAid
from backend.schemas.course import ArticleCreate, ArticleInput, ArticleResponse


def test_only_creation_allows_missing_aid():
    fields = {"title": "Replica placement", "category": "science"}
    assert ArticleCreate(**fields).aid is None
    assert ArticleCreate(**fields, aid="import-123").aid == "import-123"
    with pytest.raises(ValidationError):
        ArticleInput(**fields)
    with pytest.raises(ValidationError):
        ArticleResponse(**fields, id="example", timestamp="1506332297000")
    for invalid in ("", "../files", "1" * 129):
        with pytest.raises(ValidationError):
            ArticleCreate(**fields, aid=invalid)


def test_numeric_article_ids_preserve_full_precision():
    assert numericAid("a10") == 0
    assert numericAid("0019") == 19
    assert numericAid("9" * 128) == 10**128 - 1
