import sys
from typing import Annotated, TypeAlias

import pytest

from dishka import (
    STRICT_VALIDATION,
    Provider,
    Scope,
    decorate,
    from_context,
    make_async_container,
    make_container,
    provide,
)
from dishka.exceptions import NoContextValueError


def test_simple():
    provider = Provider()
    provider.from_context(provides=int, scope=Scope.APP)
    provider.from_context(provides=float, scope=Scope.APP)
    container = make_container(provider, context={int: 1})
    assert container.get(int) == 1
    container.close()
    assert container.get(int) == 1


@pytest.mark.asyncio
async def test_simple_async():
    provider = Provider()
    provider.from_context(provides=int, scope=Scope.APP)
    provider.from_context(provides=float, scope=Scope.APP)
    container = make_async_container(provider, context={int: 1})
    assert await container.get(int) == 1
    await container.close()
    assert await container.get(int) == 1


def test_not_found():
    provider = Provider()
    provider.from_context(provides=int, scope=Scope.APP)
    container = make_container(provider)
    with pytest.raises(NoContextValueError):
        container.get(int)


@pytest.mark.asyncio
async def test_not_found_async():
    provider = Provider()
    provider.from_context(provides=int, scope=Scope.APP)
    container = make_async_container(provider)
    with pytest.raises(NoContextValueError):
        await container.get(int)


@pytest.mark.asyncio
async def test_2components():
    class MyProvider(Provider):
        scope = Scope.APP
        component = "XXX"

        a = from_context(int)

        @provide
        def foo(self, a: int) -> float:
            return a

    container = make_async_container(MyProvider(), context={int: 1})
    assert await container.get(float, component="XXX") == 1


@pytest.mark.asyncio
async def test_2components_factory_auto_context():
    class MyProvider(Provider):
        scope = Scope.APP
        component = "XXX"

        @provide
        def get_int(self) -> int:
            return 100

        @provide
        def foo(self, a: int) -> float:
            return a

    container = make_async_container(MyProvider(), context={int: 1})
    assert await container.get(float, component="XXX") == 100


def test_decorate():
    class MyProvider(Provider):
        scope = Scope.APP

        i = from_context(int)

        @decorate
        def ii(self, i: int) -> int:
            return i + 1

    c = make_container(MyProvider(), context={int: 1})
    assert c.get(int) == 2


def test_automatic_context():
    class MyProvider(Provider):
        scope = Scope.APP

        @provide
        def ii(self, i: int) -> str:
            return str(i)

    c = make_container(MyProvider(), context={int: 1})
    assert c.get(str) == "1"


@pytest.mark.asyncio
async def test_automatic_context_async():
    class MyProvider(Provider):
        scope = Scope.APP

        @provide
        def ii(self, i: int) -> str:
            return str(i)

    c = make_async_container(MyProvider(), context={int: 1})
    assert await c.get(str) == "1"


def test_automatic_context_override():
    class MyProvider(Provider):
        scope = Scope.APP
        x = from_context(int)

    c = make_container(
        MyProvider(),
        context={int: 1},
        validation_settings=STRICT_VALIDATION,
    )
    assert c.get(int) == 1


UserId: TypeAlias = Annotated[int, "user id"]


class UserIdProvider(Provider):
    scope = Scope.APP

    user_id = from_context(provides=UserId)

    @provide
    def get_user(self, user_id: UserId) -> str:
        return f"user {user_id}"


class IntContextProvider(Provider):
    scope = Scope.APP

    user_id = from_context(provides=int)

    @provide
    def get_user(self, user_id: int) -> str:
        return f"user {user_id}"


@pytest.mark.parametrize("context_key", [UserId, int])
def test_annotated_from_context(context_key):
    container = make_container(UserIdProvider(), context={context_key: 10})
    assert container.get(str) == "user 10"
    assert container.get(int) == 10
    assert container.get(UserId) == 10


def test_annotated_context_key_for_plain_from_context():
    container = make_container(
        IntContextProvider(), context={UserId: 10},
    )
    assert container.get(str) == "user 10"
    assert container.get(int) == 10


def test_plain_context_key_wins_over_annotated():
    container = make_container(
        IntContextProvider(), context={UserId: 1, int: 2},
    )
    assert container.get(int) == 2


def test_annotated_context_in_child_scope():
    provider = Provider()
    provider.from_context(provides=UserId, scope=Scope.REQUEST)

    container = make_container(provider)
    with container({UserId: 10}) as request_container:
        assert request_container.get(int) == 10


@pytest.mark.asyncio
async def test_annotated_from_context_async():
    container = make_async_container(UserIdProvider(), context={UserId: 10})
    assert await container.get(str) == "user 10"
    assert await container.get(int) == 10
    await container.close()


if sys.version_info >= (3, 12):
    from .type_alias_type_provider import AnnotatedUserId

    class Pep695Provider(Provider):
        scope = Scope.APP

        user_id = from_context(provides=AnnotatedUserId)

        @provide
        def get_user(self, user_id: AnnotatedUserId) -> str:
            return f"user {user_id}"

    def test_pep695_annotated_alias_from_context():
        container = make_container(
            Pep695Provider(), context={AnnotatedUserId: 10},
        )
        assert container.get(str) == "user 10"
        assert container.get(int) == 10
