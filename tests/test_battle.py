"""حاسبة معركة الشعبية: the owner's bot's rules, and the page."""
from bot import battle as B
from tests.test_tglogin import env, _login_buttons_on  # noqa: F401  (fixtures)


def test_the_points_follow_the_bots_tables():
    solo, team = B.MODES["i"].tiers, B.MODES["t"].tiers
    for n, pts in ((0, 6), (2_000, 6), (2_001, 10), (15_000, 16), (15_001, 20), (500_000, 32), (900_001, 40),
                   (8_000_000, 42), (8_000_001, 44), (10**12 - 1, 44)):
        assert B.points(n, solo) == pts, n
    for n, pts in ((5_000, 6), (5_001, 10), (560_001, 34), (800_000, 34), (800_001, 36), (6_000_000, 40),
                   (6_000_001, 42)):
        assert B.points(n, team) == pts, n
    assert B.MODES["h"].tiers is B.MODES["i"].tiers  # «المنزل» is worked out like «الفردية»


def test_win_lose_and_a_tie():
    win = B.fight(300_000, 100_000, B.MODES["i"])  # 32 vs 24 points
    assert win.win and (win.my_points, win.opp_points) == (32, 24) and (win.my_result, win.opp_result) == (44, 12)
    lose = B.fight(100_000, 300_000, B.MODES["i"])
    assert not lose.win and (lose.my_result, lose.opp_result) == (12, 44)
    tie = B.fight(5_000, 5_000, B.MODES["i"])  # a tie is a loss, as in the bot
    assert not tie.win and (tie.my_result, tie.opp_result) == (7, 21)
    team = B.fight(50_000, 600_000, B.MODES["t"])  # 20 vs 34
    assert not team.win and (team.my_result, team.opp_result) == (10, 44)
    assert B.show(12.5) == "12.5" and B.show(44.0) == "44" and B.group(1234567) == "1,234,567"
    assert B.clean("٣٠٠,٠٠٠") == 300_000 and B.clean(" 1 200 ") == 1200 and B.clean("") is None
    assert B.clean("1" * 13) is None and B.mode_of("T").key == "t" and B.mode_of("x").key == "i"


async def test_the_page_is_open_to_everyone(env):  # noqa: F811
    site, _ = env
    r = await site.get("/battle")
    page = r.body.decode()
    assert r.code == 200 and "حاسبة معركة الشعبية" in page and "data-battle" in page and "data-tiers=" in page
    assert 'href="/battle"' in page and "dw-feature--vs" in page  # the side menu, and the desktop links
    assert 'name="m" value="i" checked' in page and "data-vs-verdict" in page and 'class="vs-verdict" data-vs-verdict aria-live="polite" hidden' in page
    # opened with the numbers in its link: the result is in the page already
    page = (await site.get("/battle?m=i&a=300000&b=100000")).body.decode()
    assert 'value="300,000"' in page and 'data-vs-me-res>44<' in page and 'data-vs-opp-res>12<' in page
    assert "vs-side--me is-win" in page and "vs-side--opp is-lose" in page and ">فوز<" in page
    team = (await site.get("/battle?m=t&a=50000&b=600000")).body.decode()
    assert 'name="m" value="t" checked' in team and "مجموع دعم تيمك" in team and "لكل شخص" in team
    assert ">خسارة<" in team and 'data-vs-me-res>10<' in team and 'data-vs-opp-res>44<' in team
    junk = (await site.get("/battle?m=zz&a=<b>&b=1")).body.decode()
    assert "<b>" not in junk.split("data-battle")[1].split("</form>")[0] and 'name="m" value="i" checked' in junk
