from typing import Any, Protocol

import pytest

from dishka import (
    STRICT_VALIDATION,
    AnyOf,
    Provider,
    Scope,
    ValidationSettings,
    make_container,
    provide,
    provide_all,
)
from dishka.exceptions import CycleDependenciesError


class A1:
    pass


class A2:
    pass


class BProto(Protocol):
    pass


class B(BProto):
    def __init__(self, a1: A1, a2: A2):
        self.a1 = a1
        self.a2 = a2


class C(B):
    pass


class DProto(Protocol):
    pass


class D(DProto):
    def __init__(self, b: B):
        self.b = b


class KwB:
    def __init__(self, *, a1: A1, a2: A2):
        self.a1 = a1
        self.a2 = a2


class KwD:
    def __init__(self, *, b: KwB):
        self.b = b


class DiamondLeft:
    def __init__(self, a1: A1):
        self.a1 = a1


class DiamondRight:
    def __init__(self, a1: A1):
        self.a1 = a1


class DiamondRoot:
    def __init__(self, left: DiamondLeft, right: DiamondRight):
        self.left = left
        self.right = right


class SelfCycle:
    def __init__(self, other: "SelfCycle"):
        self.other = other


class MutualCycleA:
    def __init__(self, b: "MutualCycleB"):
        self.b = b


class MutualCycleB:
    def __init__(self, a: MutualCycleA):
        self.a = a


class Cycle3A:
    def __init__(self, b: "Cycle3B"):
        self.b = b


class Cycle3B:
    def __init__(self, c: "Cycle3C"):
        self.c = c


class Cycle3C:
    def __init__(self, a: Cycle3A):
        self.a = a


def test_provide_class():
    class MyProvider(Provider):
        x = provide(B, scope=Scope.APP, recursive=True)

    container = make_container(MyProvider())
    b = container.get(B)
    assert isinstance(b, B)
    assert isinstance(b.a1, A1)
    assert isinstance(b.a2, A2)


def test_provide_instance():
    provider = Provider(scope=Scope.APP)
    provider.provide(B, recursive=True)
    container = make_container(provider)
    b = container.get(B)
    assert isinstance(b, B)
    assert isinstance(b.a1, A1)
    assert isinstance(b.a2, A2)


def test_provide_any_of():
    provider = Provider(scope=Scope.APP)
    provider.provide(source=B, provides=AnyOf[B, BProto], recursive=True)
    container = make_container(provider)
    b = container.get(B)
    assert isinstance(b, B)
    assert isinstance(b.a1, A1)
    assert isinstance(b.a2, A2)
    assert b is container.get(BProto)


def test_provide_all_class():
    class MyProvider(Provider):
        x = provide_all(B, C, scope=Scope.APP, recursive=True)

    container = make_container(
        MyProvider(),
        validation_settings=ValidationSettings(
            implicit_override=False,
        ),
    )
    b = container.get(B)
    assert isinstance(b, B)
    assert isinstance(b.a1, A1)
    assert isinstance(b.a2, A2)
    c = container.get(C)
    assert isinstance(c, B)
    assert isinstance(c.a1, A1)
    assert isinstance(c.a2, A2)


def test_provide_all_instance():
    provider = Provider(scope=Scope.APP)
    provider.provide_all(B, C, recursive=True)
    container = make_container(
        provider,
        validation_settings=ValidationSettings(
            implicit_override=False,
        ),
    )
    b = container.get(B)
    assert isinstance(b, B)
    assert isinstance(b.a1, A1)
    assert isinstance(b.a2, A2)
    c = container.get(C)
    assert isinstance(c, B)
    assert isinstance(c.a1, A1)
    assert isinstance(c.a2, A2)


def test_provide_transitive_class():
    class MyProvider(Provider):
        x = provide(D, scope=Scope.APP, recursive=True)

    container = make_container(MyProvider())
    d = container.get(D)
    assert isinstance(d, D)
    assert isinstance(d.b, B)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_transitive_instance():
    provider = Provider(scope=Scope.APP)
    provider.provide(D, recursive=True)
    container = make_container(provider)
    d = container.get(D)
    assert isinstance(d, D)
    assert isinstance(d.b, B)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_kw_only():
    provider = Provider(scope=Scope.APP)
    provider.provide(KwD, recursive=True)
    container = make_container(provider)
    d = container.get(KwD)
    assert isinstance(d, KwD)
    assert isinstance(d.b, KwB)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_method_recursive():
    class MyProvider(Provider):
        scope = Scope.APP

        @provide(recursive=True)
        def make_d(self, b: B) -> D:
            return D(b)

    provider = MyProvider()
    provided_types = {f.provides.type_hint for f in provider.factories}
    assert Any not in provided_types

    container = make_container(provider, validation_settings=STRICT_VALIDATION)
    d = container.get(D)
    assert isinstance(d, D)
    assert isinstance(d.b, B)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_method_kw_only_recursive():
    class MyProvider(Provider):
        scope = Scope.APP

        @provide(recursive=True)
        def make_kw_d(self, *, b: KwB) -> KwD:
            return KwD(b=b)

    provider = MyProvider()
    provided_types = {f.provides.type_hint for f in provider.factories}
    assert Any not in provided_types

    container = make_container(provider, validation_settings=STRICT_VALIDATION)
    d = container.get(KwD)
    assert isinstance(d, KwD)
    assert isinstance(d.b, KwB)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_any_of_transitive():
    provider = Provider(scope=Scope.APP)
    provider.provide(source=D, provides=AnyOf[D, DProto], recursive=True)
    container = make_container(provider, validation_settings=STRICT_VALIDATION)
    d = container.get(D)
    assert isinstance(d, D)
    assert d is container.get(DProto)
    assert isinstance(d.b, B)
    assert isinstance(d.b.a1, A1)
    assert isinstance(d.b.a2, A2)


def test_provide_diamond_strict():
    provider = Provider(scope=Scope.APP)
    provider.provide(DiamondRoot, recursive=True)
    container = make_container(
        provider,
        validation_settings=STRICT_VALIDATION,
    )
    root = container.get(DiamondRoot)
    assert isinstance(root, DiamondRoot)
    assert isinstance(root.left.a1, A1)
    assert root.left.a1 is root.right.a1


@pytest.mark.parametrize("cycle_cls", [SelfCycle, MutualCycleA, Cycle3A])
def test_provide_cycle(cycle_cls):
    provider = Provider(scope=Scope.APP)
    provider.provide(cycle_cls, recursive=True)
    with pytest.raises(CycleDependenciesError):
        make_container(provider, validation_settings=STRICT_VALIDATION)
