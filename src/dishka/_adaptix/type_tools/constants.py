# mypy: disable-error-code="dict-item"
import collections
import concurrent.futures
import queue
import re
import typing
from os import PathLike
from typing import TypeVar

from ..common import TypeHint, VarTuple
from ..feature_requirement import HAS_PY_315

_AnyStrT = TypeVar("_AnyStrT", str, bytes)
_T1 = TypeVar("_T1")
_T2 = TypeVar("_T2")
_T1_co = TypeVar("_T1_co", covariant=True)
_T2_co = TypeVar("_T2_co", covariant=True)
_AnyStr_co = TypeVar("_AnyStr_co", str, bytes, covariant=True)

BUILTIN_ORIGIN_TO_TYPEVARS: dict[TypeHint, VarTuple[TypeVar]] = {
    re.Pattern: (_AnyStrT, ),
    re.Match: (_AnyStrT, ),
    PathLike: (_AnyStr_co, ),
    type: (_T1,),
    list: (_T1,),
    set: (_T1,),
    frozenset: (_T1_co, ),
    collections.Counter: (_T1,),
    collections.deque: (_T1,),
    dict: (_T1, _T2),
    collections.defaultdict: (_T1, _T2),
    collections.OrderedDict: (_T1, _T2),
    collections.ChainMap: (_T1, _T2),
    queue.Queue: (_T1, ),
    queue.PriorityQueue: (_T1, ),
    queue.LifoQueue: (_T1, ),
    queue.SimpleQueue: (_T1, ),
    concurrent.futures.Future: (_T1, ),
}

if HAS_PY_315:
    BUILTIN_ORIGIN_TO_TYPEVARS[frozendict] = (_T1, _T2_co)
    BUILTIN_ORIGIN_TO_TYPEVARS[typing.TypeForm] = (_T1_co,)
