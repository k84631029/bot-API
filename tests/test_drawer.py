"""The phone's side menu (☰): the account card, our games, the account and help links, and
logging out for a signed-in customer; a sign-in button and no account links for a guest;
transfer links only while transfers between customers are on."""
from decimal import Decimal

from tests.test_tglogin import CUSTOMER, cookie_of, env, tapped  # noqa: F401


async def _signed_in(site) -> str:
    return cookie_of(await site.get("/auth/tg/shop?" + tapped(CUSTOMER)), "trs")


def _menu(page: str) -> str:
    start = page.index('<div class="drawer"')
    return page[start:page.index("</aside>", start)]


async def test_menu_signed_in(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.svc.repo.adjust_balance(CUSTOMER, Decimal("12.50"), "owner_credit")
    await h.svc.repo.set_products_visible([18, 19, 20, 365], True)
    h.svc.runtime.invalidate()
    page = (await site.get("/", await _signed_in(site))).body.decode()
    assert "data-drawer-open" in page and 'aria-controls="drawer"' in page
    menu = _menu(page)
    assert "dw-who" in menu and "12.50" in menu and 'href="/wallet"' in menu
    for href in ('href="/ids"', 'href="/statement"', 'href="/security"', 'href="/support"', 'href="/v"', 'href="/games"'):
        assert href in menu, href
    assert "dw-game" in menu and "data-logout" in menu
    assert 'href="/transfer"' not in menu and 'href="/transfers"' not in menu  # transfers are off


async def test_menu_shows_transfers_when_on(env):  # noqa: F811
    site, _ = env
    h = site.h
    await h.svc.repo.update_settings(transfers_enabled=True)
    h.svc.runtime.invalidate()
    menu = _menu((await site.get("/", await _signed_in(site))).body.decode())
    assert 'href="/transfer"' in menu and 'href="/transfers"' in menu


async def test_menu_for_a_guest(env):  # noqa: F811
    site, _ = env
    menu = _menu((await site.get("/")).body.decode())
    assert "dw-guest" in menu and "dw-who" not in menu and "data-logout" not in menu
    for href in ('href="/ids"', 'href="/statement"', 'href="/security"'):
        assert href not in menu, href
    assert 'href="/support"' in menu and 'href="/v"' in menu
