import pytest
from datasette.app import Datasette


def ts_headers(login=None, name=None, picture=None):
    headers = {}
    if login is not None:
        headers["Tailscale-User-Login"] = login
    if name is not None:
        headers["Tailscale-User-Name"] = name
    if picture is not None:
        headers["Tailscale-User-Profile-Pic"] = picture
    return headers


def make_datasette(**plugin_config):
    return Datasette(
        memory=True,
        config={"plugins": {"datasette-auth-tailscale": plugin_config}},
    )


@pytest.mark.asyncio
async def test_plugin_is_installed():
    datasette = make_datasette(require_tailscale=False)
    response = await datasette.client.get("/-/plugins.json")
    assert response.status_code == 200
    installed_plugins = {p["name"] for p in response.json()}
    assert "datasette-auth-tailscale" in installed_plugins


@pytest.mark.asyncio
async def test_actor_from_full_identity_headers():
    ds = make_datasette()
    response = await ds.client.get(
        "/-/actor.json",
        headers=ts_headers(
            login="alice@example.com",
            name="Alice Architect",
            picture="https://example.com/alice.jpg",
        ),
    )
    assert response.status_code == 200
    actor = response.json()["actor"]
    assert actor == {
        "id": "alice@example.com",
        "display": "Alice Architect",
        "picture": "https://example.com/alice.jpg",
    }


@pytest.mark.asyncio
async def test_actor_with_only_login():
    ds = make_datasette()
    response = await ds.client.get(
        "/-/actor.json",
        headers=ts_headers(login="bob@example.com"),
    )
    assert response.json()["actor"] == {"id": "bob@example.com"}


@pytest.mark.asyncio
async def test_rfc2047_decoding_of_name():
    ds = make_datasette()
    response = await ds.client.get(
        "/-/actor.json",
        headers=ts_headers(
            login="ferris@example.com",
            name="=?utf-8?q?Ferris_B=C3=BCller?=",
        ),
    )
    actor = response.json()["actor"]
    assert actor["display"] == "Ferris Büller"


@pytest.mark.asyncio
async def test_require_tailscale_default_blocks_unauthenticated():
    ds = make_datasette()
    response = await ds.client.get("/-/actor.json")
    assert response.status_code == 403
    assert "Tailscale identity headers" in response.text


@pytest.mark.asyncio
async def test_require_tailscale_disabled_allows_unauthenticated():
    ds = make_datasette(require_tailscale=False)
    response = await ds.client.get("/-/actor.json")
    assert response.status_code == 200
    assert response.json()["actor"] is None


@pytest.mark.asyncio
async def test_require_tailscale_passes_through_with_login_header():
    ds = make_datasette()  # default require_tailscale=True
    response = await ds.client.get(
        "/-/actor.json",
        headers=ts_headers(login="alice@example.com"),
    )
    assert response.status_code == 200
    assert response.json()["actor"]["id"] == "alice@example.com"


@pytest.mark.asyncio
async def test_invalid_settings_rejected_at_startup():
    ds = make_datasette(require_tailscale="not-a-bool", unknown_key=1)
    with pytest.raises(Exception):
        await ds.invoke_startup()
