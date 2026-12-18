from typing import TypeVar

import pytest

from dishka import (
    STRICT_VALIDATION,
    Has,
    Marker,
    Provider,
    Scope,
    activate,
    decorate,
    make_container,
    provide,
)
from dishka.exceptions import ImplicitOverrideDetectedError


@pytest.mark.parametrize(("active", "value"), [
    (True, "ad"),
    (False, "a"),
])
def test_decorate(*, active: bool, value: str):
    class MyProvider(Provider):
        @activate(Marker("A"))
        def is_active(self):
            return active

        @provide
        def make_str(self) -> str:
            return "a"

        @decorate(when=Marker("A"))
        def decorate_str(self, old_value: str) -> str:
            return old_value + "d"

    c = make_container(MyProvider(scope=Scope.APP))
    assert c.get(str) == value


@pytest.mark.parametrize(("active", "value"), [
    (True, "ad"),
    (False, "a"),
])
def test_decorate_selector(*, active: bool, value: str):
    class MyProvider(Provider):
        @activate(Marker("A"))
        def is_active(self):
            return active

        @provide
        def make_str(self) -> str:
            return "a"

        @provide(when=Has(float))
        def make_str2(self) -> str:
            return "b"

        @decorate(when=Marker("A"))
        def decorate_str(self, old_value: str) -> str:
            return old_value + "d"

    c = make_container(MyProvider(scope=Scope.APP))
    assert c.get(str) == value


def test_decorate_override():
    class MyProvider(Provider):
        @provide
        def make_str(self) -> str:
            return "a"

        @provide(override=True)
        def make_str2(self) -> str:
            return "b"

        @decorate(when=Has(float))
        def decorate_str(self, old_value: str) -> str:
            return old_value + "d"

    c = make_container(
        MyProvider(scope=Scope.APP),
        validation_settings=STRICT_VALIDATION,
    )
    assert c.get(str) == "b"


def test_decorate_override_implicit():
    class MyProvider(Provider):
        @provide
        def make_str(self) -> str:
            return "a"

        @provide
        def make_str2(self) -> str:
            return "b"

        @decorate(when=Has(float))
        def decorate_str(self, old_value: str) -> str:
            return old_value + "d"

    with pytest.raises(ImplicitOverrideDetectedError):
        make_container(
            MyProvider(scope=Scope.APP),
            validation_settings=STRICT_VALIDATION,
        )


def test_decorator_static_evaluation_reuses_cached_value_in_container():
    calls = 0

    class MyProvider(Provider):
        scope = Scope.APP

        @provide(allow_static_evaluation=True)
        def make_str(self) -> str:
            return "a"

        @decorate(allow_static_evaluation=True)
        def decorate_str(self, old_value: str) -> str:
            nonlocal calls
            calls += 1
            return old_value + "d"

        @activate(Marker("A"))
        def is_active(self, decorated: str) -> bool:
            return decorated == "ad"

        @provide(when=Marker("A"))
        def make_int(self) -> int:
            return 1

    container = make_container(MyProvider())

    assert calls == 1
    assert container.get(str) == "ad"
    assert calls == 1


@pytest.mark.parametrize(("active", "expected_type", "expected_log"), [
    (False, "Plain", ["decorated"]),
    (True, "Alt", ["decorated"]),
])
def test_generic_decorator_with_conditional_alias(
    *,
    active: bool,
    expected_type: str,
    expected_log: list[str],
):
    t_var = TypeVar("t_var")
    marker = Marker("m")

    class Plain:
        def __init__(self) -> None:
            self.log: list[str] = []

    class Alt(Plain):
        pass

    def dec(x: t_var) -> t_var:
        x.log.append("decorated")
        return x

    provider = Provider(scope=Scope.APP)
    provider.provide(Plain)
    provider.provide(Alt)
    provider.alias(Alt, provides=Plain, when=marker)
    provider.activate(lambda: active, marker)

    decorators = Provider(scope=Scope.APP)
    decorators.decorate(dec)

    container = make_container(provider, decorators)
    res = container.get(Plain)
    assert type(res).__name__ == expected_type
    assert res.log == expected_log


@pytest.mark.parametrize(("active", "expected_type"), [
    (False, "Plain"),
    (True, "Alt"),
])
def test_generic_decorator_conditional_alias_before_factory(
    *,
    active: bool,
    expected_type: str,
):
    t_var = TypeVar("t_var")
    marker = Marker("m")

    class Plain:
        def __init__(self) -> None:
            self.log: list[str] = []

    class Alt(Plain):
        pass

    def dec(x: t_var) -> t_var:
        x.log.append("decorated")
        return x

    provider = Provider(scope=Scope.APP)
    provider.provide(Alt)
    provider.alias(Alt, provides=Plain, when=marker)
    provider.provide(Plain, when=~marker)
    provider.activate(lambda: active, marker)

    decorators = Provider(scope=Scope.APP)
    decorators.decorate(dec)

    container = make_container(provider, decorators)
    res = container.get(Plain)
    assert type(res).__name__ == expected_type
    assert res.log == ["decorated"]
