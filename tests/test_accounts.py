import pytest

from liubovi.application.ports import Audio
from liubovi.bootstrap import build_container, build_root
from liubovi.domain.errors import InvalidInput, NotSignedIn, WrongPassword
from liubovi.domain.language import BaseLanguage, Language, Level

PT, RU, PL = BaseLanguage.PORTUGUESE, {Language.RUSSIAN: Level.B1}, {Language.POLISH: Level.A1}


@pytest.fixture
async def root(settings, outside, clock):
    async with build_root(settings, outside, clock) as root:
        yield root


async def space(root, token):
    return await root.spaces.container((await root.accounts.current(token)).id)


async def test_accounts_do_not_see_each_other(root):
    russian = await space(root, await root.accounts.create("Ciri", PT, RU))
    polish = await space(root, await root.accounts.create("Ciri", PT, PL))
    await russian.community.add_agent((await russian.community.templates())[0])
    assert len(await russian.chat.all()) == 1
    assert (await polish.community.agents(), await polish.chat.all()) == ([], [])
    assert [a.languages for a in await root.accounts.all()] == [list(RU), list(PL)]


async def test_passwords(root):
    with pytest.raises(InvalidInput):
        await root.accounts.create("Ciri", PT, RU, "short")
    first = await root.accounts.create("Ciri", PT, RU, "zażółć gęślą")
    [listed] = await root.accounts.all()
    assert listed.has_password
    for wrong in ("", "zażółć gęsią"):
        with pytest.raises(WrongPassword):
            await root.accounts.enter(listed.id, wrong)
    other = await root.accounts.enter(listed.id, "zażółć gęślą")

    account = await root.accounts.current(first)
    assert "zażółć" not in account.password_hash
    with pytest.raises(WrongPassword):
        await root.accounts.change_password(account, "", "")
    new = await root.accounts.change_password(account, "zażółć gęślą", "")
    # Every session from before the change is over.
    for token in (first, other):
        with pytest.raises(NotSignedIn):
            await root.accounts.current(token)
    assert (await root.accounts.current(new)).password_hash is None
    await root.accounts.enter(listed.id)


async def test_sessions_end(root, clock):
    token = await root.accounts.create("Ciri", PT, RU)
    second = await root.accounts.create("Ciri", PT, PL)
    await root.accounts.leave(token)
    clock.advance(days=366)
    for gone in (token, second, "made up", None):
        with pytest.raises(NotSignedIn):
            await root.accounts.current(gone)


async def test_deleting_an_account_erases_only_its_data(root, settings):
    token = await root.accounts.create("Ciri", PT, RU, "long enough")
    kept = await space(root, await root.accounts.create("Ciri", PT, PL))
    account = await root.accounts.current(token)
    with pytest.raises(WrongPassword):
        await root.accounts.delete(account, "")
    await root.accounts.delete(account, "long enough")
    assert not root.spaces.folder(account.id).exists()
    assert len(list((settings.data_dir / "accounts").iterdir())) == 1
    assert (await kept.community.profile()).levels == PL
    with pytest.raises(NotSignedIn):
        await root.accounts.current(token)


async def test_the_single_user_from_before_becomes_an_account(settings, outside, clock):
    async with build_container(settings, settings.data_dir, outside, clock) as old:
        await old.community.onboard("Ciri", PT, RU)
        await old.community.add_agent((await old.community.templates())[0])
        [chat] = await old.chat.all()
        sent = await old.chat.send_audio(chat.conversation.id, Audio(b"opus", "audio/webm"))
    for _ in range(2):  # The second start has nothing left to move.
        async with build_root(settings, outside, clock) as root:
            [account] = await root.accounts.all()
            assert (account.name, account.has_password) == ("Ciri", False)
            moved = await root.spaces.container(account.id)
            assert await moved.chat.history(chat.conversation.id) == [sent]
            assert (await moved.chat.audio_of(sent.id)).data == b"opus"
    assert not (settings.data_dir / "liubovi.db").exists()


async def test_an_interrupted_move_is_resumed(settings, outside, clock):
    async with build_container(settings, settings.data_dir, outside, clock) as old:
        await old.community.onboard("Ciri", PT, RU)
    async with build_root(settings, outside, clock) as root:
        [account] = await root.accounts.all()
        folder = root.spaces.folder(account.id)
    (folder / "liubovi.db").rename(settings.data_dir / "liubovi.db")
    async with build_root(settings, outside, clock) as root:
        assert [a.id for a in await root.accounts.all()] == [account.id]


async def test_the_check_of_a_session_allows_its_whole_life(root, clock):
    token = await root.accounts.create("Ciri", PT, RU)
    clock.advance(days=364)
    assert await root.accounts.current(token)
