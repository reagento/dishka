from typing import TYPE_CHECKING, Any, Callable, TypeVar, Union

K_contra = TypeVar("K_contra", contravariant=True)
V_co = TypeVar("V_co", covariant=True)
T = TypeVar("T")

Loader = Callable[[Any], V_co]
Dumper = Callable[[K_contra], Any]
Converter = Callable[..., Any]
Coercer = Callable[[Any, Any], Any]
OneArgCoercer = Callable[[Any], Any]

TypeHint = Any

VarTuple = tuple[T, ...]

Catchable = Union[type[BaseException], VarTuple[type[BaseException]]]
