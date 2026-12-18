__all__ = ["TypeForm"]

import sys

if sys.version_info >= (3, 15):
    from typing import TypeForm
else:
    from typing import Generic, TypeVar

    T = TypeVar("T")

    class TypeForm(Generic[T]):
        pass
