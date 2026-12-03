from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import pytest
from taskiq import AsyncBroker, Context, InMemoryBroker, TaskiqDepends

from dishka import FromDishka, Provider, Scope, make_async_container
from dishka.integrations.taskiq import get_container, inject, setup_dishka
from .utils import PickleResultBackend

provider = Provider(scope=Scope.REQUEST)
provider.provide(lambda: hash("dishka"), provides=int)


async def return_int_task(data: FromDishka[int]) -> int:
    return data


async def task_with_kwargs(
    _: FromDishka[int],
    **kwargs: str,
) -> dict[str, str]:
    return kwargs


async def task_with_requeue(
    _: FromDishka[int], context: Annotated[Context, TaskiqDepends()],
) -> int:
    requeue_count = int(context.message.labels.get("X-Taskiq-requeue", 0))
    if requeue_count == 0:
        await context.requeue()
    return requeue_count


@asynccontextmanager
async def create_broker() -> AsyncIterator[AsyncBroker]:
    in_memory_broker = InMemoryBroker().with_result_backend(
        PickleResultBackend(),
    )
    container = make_async_container(provider)
    setup_dishka(
        container,
        in_memory_broker,
    )

    await in_memory_broker.startup()
    yield in_memory_broker
    await in_memory_broker.shutdown()
    await container.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_func",
    [
        (inject(return_int_task)),
        (inject(patch_module=True)(return_int_task)),
    ],
)
async def test_return_int_task(task_func) -> None:
    async with create_broker() as broker:
        task = broker.task(task_func)
        kiq = await task.kiq()
        result = await kiq.wait_result()
        assert result.return_value == hash("dishka")


@pytest.mark.asyncio
async def test_get_container_returns_configured_container() -> None:
    broker = InMemoryBroker()
    container = make_async_container(provider)
    setup_dishka(container, broker)

    assert get_container(broker) is container

    await container.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_func",
    [
        (inject(task_with_kwargs)),
        (inject(patch_module=True)(task_with_kwargs)),
    ],
)
async def test_task_with_kwargs(task_func) -> None:
    async with create_broker() as broker:
        task = broker.task(task_func)
        kwargs = {"key": "value"}

        kiq = await task.kiq(**kwargs)
        result = await kiq.wait_result()

        assert result.return_value == kwargs


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("task_func", "default_name"),
    [
        (inject(return_int_task), "dishka.integrations.base:return_int_task"),
        (
            inject(patch_module=True)(return_int_task),
            "tests.integrations.taskiq.test_taskiq:return_int_task",
        ),
    ],
)
async def test_task_default_name(task_func, default_name) -> None:
    async with create_broker() as broker:
        task = broker.task(task_func)
        assert task.task_name == default_name


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_func",
    [
        (inject(task_with_requeue)),
        (inject(patch_module=True)(task_with_requeue)),
    ],
)
async def test_task_with_requeue(task_func):
    async with create_broker() as broker:
        task = broker.task(task_func)
        kiq = await task.kiq()
        result = await kiq.wait_result()
        assert result.return_value >= 1


class TaskError(Exception):
    pass


async def task_with_error(_: FromDishka[int]) -> None:
    raise TaskError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task_func",
    [
        (inject(task_with_error)),
        (inject(patch_module=True)(task_with_error)),
    ],
)
async def test_task_error_sent_to_finalizer(task_func) -> None:
    finalized = []

    async def get_int() -> AsyncIterator[int]:
        finalized.append((yield 1))

    error_provider = Provider(scope=Scope.REQUEST)
    error_provider.provide(get_int, provides=int)
    broker = InMemoryBroker().with_result_backend(PickleResultBackend())
    container = make_async_container(error_provider)
    setup_dishka(container, broker)
    await broker.startup()
    task = broker.task(task_func)
    result = await (await task.kiq()).wait_result()
    await broker.shutdown()
    await container.close()

    assert result.is_err
    assert len(finalized) == 1
    assert isinstance(finalized[0], TaskError)
