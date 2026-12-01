import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from dishka import (
    AsyncContainer,
    Container,
    Has,
    Marker,
    Provider,
    Scope,
    activate,
    make_async_container,
    make_container,
    provide,
)


class SyncProvider(Provider):
    def __init__(self, event: threading.Event, mock: Mock):
        super().__init__()
        self.event = event
        self.mock = mock

    @provide(scope=Scope.APP)
    def get_int(self) -> int:
        self.event.wait()
        return self.mock()

    @provide(scope=Scope.APP)
    def get_str(self, value: int) -> str:
        return "str"


def sync_get(container: Container):
    container.get(str)


@pytest.mark.repeat(10)
def test_cache_sync():
    int_getter = Mock(return_value=123)
    event = threading.Event()
    provider = SyncProvider(event, int_getter)
    with ThreadPoolExecutor() as pool:
        container = make_container(provider, lock_factory=threading.Lock)
        pool.submit(sync_get, container)
        pool.submit(sync_get, container)
        time.sleep(0.01)
        event.set()
    int_getter.assert_called_once_with()


class AsyncProvider(Provider):
    def __init__(self, event: asyncio.Event, mock: Mock):
        super().__init__()
        self.event = event
        self.mock = mock

    @provide(scope=Scope.APP)
    async def get_int(self) -> int:
        await self.event.wait()
        return self.mock()

    @provide(scope=Scope.APP)
    def get_str(self, value: int) -> str:
        return "str"


async def async_get(container: AsyncContainer):
    await container.get(str)


@pytest.mark.repeat(10)
@pytest.mark.asyncio
async def test_cache_async():
    int_getter = Mock(return_value=123)
    event = asyncio.Event()
    provider = AsyncProvider(event, int_getter)

    container = make_async_container(provider, lock_factory=asyncio.Lock)
    t1 = asyncio.create_task(async_get(container))
    t2 = asyncio.create_task(async_get(container))
    await asyncio.sleep(0.01)
    event.set()
    await t1
    await t2

    int_getter.assert_called_once_with()


class Config:
    pass


class ConditionalProvider(Provider):
    scope = Scope.APP
    config = provide(Config, when=Marker("enabled"))

    @activate(Marker("enabled"))
    def enabled(self, value: int) -> bool:
        return bool(value)

    @provide(scope=Scope.REQUEST, when=Has(Config))
    def configured(self) -> str:
        return "configured"


def test_parent_activation_uses_app_lock_sync():
    app_lock = threading.Lock()
    provider = ConditionalProvider()

    def get_int() -> int:
        assert app_lock.locked()
        return 1

    provider.provide(get_int)
    app = make_container(provider, lock_factory=lambda: app_lock)
    with app() as request:
        assert request.get(str) == "configured"


@pytest.mark.asyncio
async def test_parent_activation_shares_app_cache_async():
    event = asyncio.Event()
    int_getter = Mock(return_value=123)
    app = make_async_container(
        AsyncProvider(event, int_getter), ConditionalProvider(),
    )
    async with app() as first, app() as second:
        requests = asyncio.gather(first.get(str), second.get(str))
        # Let both requests reach the lock or the factory before releasing it.
        asyncio.get_running_loop().call_soon(event.set)
        assert await asyncio.wait_for(requests, 5) == [
            "configured", "configured",
        ]
    int_getter.assert_called_once_with()
