"""REST client: auth, paging, retry on transient errors. Uses the bundled mock API."""
import pytest

from ridgehub.api import ApiError, RestClient
from ridgehub.mock_api import Handler, serve


@pytest.fixture
def api():
    srv, url = serve()
    yield url
    srv.shutdown()


def test_paging_returns_all_items(api):
    c = RestClient(api, token="demo-token")
    items = list(c.paginate("/eln/compounds", page_size=3))
    assert len(items) == 14 and len({i["eln_id"] for i in items}) == 14


def test_missing_token_is_rejected(api):
    with pytest.raises(ApiError, match="401"):
        RestClient(api).get("/eln/compounds")


def test_retry_on_503(api):
    Handler.fail_next = 2
    c = RestClient(api, token="demo-token", retries=3, backoff=0.01)
    assert c.get("/eln/compounds", page=1, page_size=1)["items"]
    Handler.fail_next = 0


def test_gives_up_after_retries(api):
    Handler.fail_next = 5
    c = RestClient(api, token="demo-token", retries=1, backoff=0.01)
    with pytest.raises(ApiError):
        c.get("/eln/compounds")
    Handler.fail_next = 0


def test_since_filter(api):
    c = RestClient(api, token="demo-token")
    items = list(c.paginate("/eln/compounds", since="2026-11-29T00:00:00Z"))
    assert 0 < len(items) < 14
