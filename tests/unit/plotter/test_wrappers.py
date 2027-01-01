import re
from enum import Enum, auto
from typing import Protocol

import pytest

from dishka import (
    Provider,
    Scope,
    alias,
    decorate,
    make_async_container,
    make_container,
    provide,
)
from dishka.plotter import render_d2, render_mermaid


class P(Protocol):
    pass


class MyProvider(Provider):
    component = "XXX"

    @provide(scope=Scope.APP)
    def foo(self) -> int:
        return 1

    @provide(scope=Scope.REQUEST)
    def bar(self, i: int) -> P:
        ...

    @decorate
    def foobar(self, i: int) -> int:
        return i

    float_alias = alias(source=int, provides=float)


class Comp(Enum):
    DB = auto()


ANON = object()


class EnumComponentProvider(Provider):
    component = Comp.DB

    @provide(scope=Scope.APP)
    def value(self) -> int:
        return 1


class ObjectComponentProvider(Provider):
    component = ANON

    @provide(scope=Scope.APP)
    def value(self) -> float:
        return 1.0


@pytest.mark.parametrize("container", [
    make_container(MyProvider()),
    make_async_container(MyProvider()),
    make_container(EnumComponentProvider(), ObjectComponentProvider()),
    make_async_container(EnumComponentProvider(), ObjectComponentProvider()),
])
@pytest.mark.parametrize("renderer", [
    render_d2, render_mermaid,
])
def test_wrapper(container, renderer):
    assert renderer(container)


class Base:
    pass


class Middle(Base):
    pass


class Leaf(Middle):
    pass


class Consumer:
    def __init__(self, dep: Base) -> None:
        self.dep = dep


def test_chained_alias_links_to_target_node():
    provider = Provider(scope=Scope.APP)
    provider.provide(Leaf)
    provider.alias(source=Leaf, provides=Middle)
    provider.alias(source=Middle, provides=Base)
    provider.provide(Consumer)

    container = make_container(provider)
    try:
        mermaid = render_mermaid(container)
        d2 = render_d2(container)
    finally:
        container.close()

    mermaid_classes = set(re.findall(r"class (factory\d+)\[", mermaid))
    mermaid_edges = re.findall(r"(factory\d+) <\.\. (factory\d+):", mermaid)
    assert mermaid_edges
    for src_id, dst_id in mermaid_edges:
        assert src_id in mermaid_classes
        assert dst_id in mermaid_classes

    d2_nodes = set(re.findall(r"(factory\d+): \"", d2))
    d2_edges = re.findall(r"\.(factory\d+) --> [^\s]+\.(factory\d+):", d2)
    assert d2_edges
    for src_id, dst_id in d2_edges:
        assert src_id in d2_nodes
        assert dst_id in d2_nodes
