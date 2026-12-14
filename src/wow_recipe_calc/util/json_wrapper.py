#  Copyright (C) 2026  Kevin Tyrrell
#  GUI-driven WoW profession analyzer for material aggregation, cost calculation, and optimized crafting sequences
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program.  If not, see <https://www.gnu.org/licenses/>

"""
Dot-accessible wrappers around JSON files, specialized by root kind (dict or list).

    cfg = edit_json(path, dict).load()      # MutableDictFile
    cfg.settings.volume = 50
    cfg.settings.effects.append("reverb")
    cfg.save()

    students = read_json(path, list).load() # ReadOnlyListFile
    print(students[5].courses[3].course_id)

    ro = cfg.readonly                       # read-only view over the same data
    ro.settings.volume = 60                 # raises AttributeError

Design:
  * The kind of every node (dict or list) is decided once, when a raw value is wrapped
    (see _wrap_value). From then on the node's *class* says what it supports: dict views have
    get()/keys()/attribute access, list views have slicing; neither pretends to be the other.
  * Mutable views extend read-only views (like Mapping / MutableMapping). Mutability propagates
    to children through _wrap_value.
  * Only root (file) wrappers have path / load() / save(). Child views never do.
  * Views are thin windows onto the original dict/list; nothing is copied on read. Replacing a
    node, or calling load() again, detaches views obtained earlier.
  * Values assigned through a mutable view are validated and deep-copied (see _plain).
  * Attribute access maps to JSON object keys, except names starting with "_" or colliding with a
    method/property of the view. Use item syntax (node["items"]) for those and for keys that are
    not identifiers.
  * Not thread-safe.
"""

from __future__ import annotations

import os
import json
import shutil

from tempfile import mkstemp as make_temp
from copy import deepcopy
from math import isfinite
from pathlib import Path
from collections.abc import Iterable, Iterator, KeysView, Mapping
from typing import Any, NoReturn, Optional, Self, SupportsIndex, overload, ClassVar, TypeVar, Generic

from wow_recipe_calc.env.constants import FILE_ENCODING

type _Simple = Optional[str | int | float | bool]
# Data which can be serialized to disk through the JSON library
type _JSONValue = _Simple | list[_JSONValue] | dict[str, _JSONValue]
type _JSONObject = dict[str, _JSONValue]
type _JSONArray = list[_JSONValue]

# A precise type union would make chained access such as
# `students[5].courses[3].course_id` a type error at every step
type _Node = Any

_P = TypeVar("_P", _JSONObject, _JSONArray)

def _raise_float_constant(name: str) -> NoReturn:  # float's NaN, inf, -inf are not JSON-allowed
    raise ValueError(f"invalid JSON constant: {name}")

def _convert_to_json_field(value: object) -> _JSONValue:  # JSON does not support all Python values
    if isinstance(value, _ContainerView):  # unwrap
        value = value._payload
    if value is None or isinstance(value, (bool, int, str)): return value  # primitive
    if isinstance(value, float):
        return value if isfinite(value) else _raise_float_constant(str(value))
    if isinstance(value, (list, tuple)):
        return [ _convert_to_json_field(v) for v in value ]  # recursive parse
    if isinstance(value, dict):
        return _convert_to_json_object(value)
    raise TypeError(f"value is not JSON-serializable: { type(value).__name__ }")

def _convert_to_json_object(value: Mapping[str, object]) -> _JSONObject:
    parsed: _JSONObject = dict()
    for k, v in value.items():
        if not isinstance(k, str):
            raise TypeError(f"JSON object keys must be str, received: { type(k).__name__ }")
        parsed[k] = _convert_to_json_field(v)  # recursive parse
    return parsed


# sentinel: distinguishes "no default given" from default = None
_MISSING: Final = object()


class _ContainerView(Generic[_P]):
    _MUTABLE: ClassVar[bool] = False  # by default, wrappers are read-only
    _BASE_CONTAINER: ClassVar[type[Any]]  # dict or list; set by _DictView / _ListView (a ClassVar cannot mention _P)

    def __init__(self, payload: _P) -> None:
        self._payload: _P = payload  # underlying dict / list instance

    def _wrap(self, value: _JSONValue) -> _Simple | _DictView | _ListView:
        # Mutable views subclass read-only ones, so this annotation holds for both families.
        return _wrap_value(value, self._MUTABLE)

    def python_repr(self) -> _JSONValue:
        """
        :return: Python representation of the wrapper
        """
        return deepcopy(self._payload)

    def __len__(self) -> int:
        """
        :return: Number of elements stored inside the wrapped container
        """
        return len(self._payload)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _ContainerView):
            return bool(self._payload == other._payload)
        return bool(self._payload == other)

    # mutable data is unhashable, thus the wrapper is unhashable
    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._payload!r})"  # defer repr to the internal container
    def __str__(self) -> str: return str(self._payload)


class _DictView(_ContainerView[dict[str, _JSONValue]]):
    _BASE_CONTAINER = dict

    @property
    def readonly(self) -> _DictView:
        """
        :return: Read-only view of the wrapper
        """
        return _DictView(self._payload) if self._MUTABLE else self  # already read-only: nothing to do

    def get(self, key: str, default: object = None) -> _Node:
        """
        :param key: Key to be queried
        :param default: Default value to return if key is not found, or None
        :return: Value associated with the key, or default
        """
        payload: dict[str, _JSONValue] = self._payload
        return self._wrap(payload[key]) if key in payload else default

    def keys(self) -> KeysView[str]:
        """
        :return: Read-only view into all keys of the underlying dictionary
        """
        return self._payload.keys()

    def values(self) -> list[_Node]:
        """
        :return: Recursively-wrapped list of values of the underlying dictionary
        """
        return [ self._wrap(v) for v in self._payload.values() ]

    def items(self) -> list[tuple[str, _Node]]:
        """
        :return: Recursively-wrapped list of key/value pairs of the underlying dictionary
        """
        return [ (k, self._wrap(v)) for k, v in self._payload.items() ]

    # keys don't need wrapping because they are guaranteed strings
    def __iter__(self) -> Iterator[str]: return iter(self._payload)
    def __contains__(self, key: object) -> bool: return key in self._payload

    def __getattr__(self, name: str) -> _Node:  # __getattr__ dunder is only called when attribute search fails
        if self._verify_name(name, strict = False):  # ensure encapsulation
            try:
                return self._wrap(self._payload[name])
            except KeyError:
                pass
        raise AttributeError(f"{type(self).__name__} has no attribute {name!r}")

    def __getitem__(self, key: str) -> _Node:  # wrap internal elements as they are requested
        return self._wrap(self._payload[key])

    def __setattr__(self, name: str, value: object) -> None:
        self._verify_name(name, negate = True)
        object.__setattr__(self, name, value)

    def __delattr__(self, name: str) -> None:
        self._verify_name(name, negate = True)
        object.__delattr__(self, name)

    def __dir__(self) -> list[str]:  # assist linter to know about key/value pairs of the underlying dict
        names: set[str] = set(super().__dir__())
        names.update(k for k in self._payload if k.isidentifier() and self._verify_name(k, strict = False))
        return sorted(names)

    def _verify_name(self, name: str, *, strict = True, negate = False) -> bool:  # read-only defense
        valid: bool = not name.startswith("_")
        if negate: valid = not valid
        if not valid:
            if strict: raise AttributeError(f"{type(self).__name__} is read-only: {name!r}")
            return False
        return True


class _ListView(_ContainerView[list[_JSONValue]]):
    _BASE_CONTAINER = list

    @property
    def readonly(self) -> _ListView:
        """
        :return: Read-only view of the wrapper
        """
        return _ListView(self._payload) if self._MUTABLE else self  # already read-only: nothing to do

    @overload
    def __getitem__(self, key: SupportsIndex) -> _Node:
        ...

    @overload
    def __getitem__(self, key: slice) -> list[_Node]:
        ...

    def __getitem__(self, key: SupportsIndex | slice) -> _Node | list[_Node]:
        if isinstance(key, slice):
            return [self._wrap(v) for v in self._payload[key]]
        return self._wrap(self._payload[key])

    def __iter__(self) -> Iterator[_Node]:
        return (self._wrap(v) for v in self._payload)

    def __contains__(self, item: object) -> bool:
        if isinstance(item, _ContainerView): item = item._payload
        return item in self._payload


class _MutableDictView(_DictView):
    _MUTABLE = True

    def update(self, other: Mapping[str, object] | Iterable[tuple[str, object]] = (), /, **kwargs: object) -> None:
        """
        :param other: Collection of key/value pairs to be placed into the mapping
        :param kwargs: Additional key/value pairs to be placed into the mapping
        """
        if isinstance(other, Mapping):
            merged: dict[str, object] = dict(other.items())
        else: merged = dict(other)
        merged.update(kwargs)
        self._payload.update(_convert_to_json_object(merged))

    def pop(self, key: str, default: object = _MISSING) -> _Node:
        """
        :param key: Key to retrieve the value of
        :param default: Default value to return if the key does not exist
        :return: Value of the corresponding key/value pair, or default if DNE
        """
        if key in self._payload: return self._wrap(self._payload.pop(key))
        if default is _MISSING: raise KeyError(key)
        return default  # caller supplies default, so do not wrap it

    def __setitem__(self, key: str, value: object) -> None:
        if not isinstance(key, str):
            raise TypeError(f"JSON object keys must be str, got {type(key).__name__}")
        self._payload[key] = _convert_to_json_field(value)

    def __delitem__(self, key: str) -> None: del self._payload[key]

    def __setattr__(self, name: str, value: object) -> None:
        if not self._verify_name(name, strict = False):
            object.__setattr__(self, name, value)  # allow internal definitions
        elif hasattr(type(self), name): self._reserved_member(name)
        else: self[name] = value

    def __delattr__(self, name: str) -> None:
        if name.startswith("_"):
            object.__delattr__(self, name)
        elif hasattr(type(self), name): self._reserved_member(name)
        elif name in self._payload:
            del self._payload[name]
        else: raise AttributeError(name)

    def _reserved_member(self, name: str) -> None:
        raise AttributeError(f"{name!r} is a reserved class attribute")


class _MutableListView(_ListView):
    _MUTABLE = True

    def append(self, value: object) -> None:
        """
        :param value: Value to be appended to the list
        """
        self._payload.append(_convert_to_json_field(value))

    def extend(self, values: Iterable[object]) -> None:
        """
        :param values: Values to be appended onto the list
        """
        converted: list[_JSONValue] = [ _convert_to_json_field(v) for v in values ]
        self._payload.extend(converted)

    def insert(self, index: SupportsIndex, value: object) -> None:
        """
        :param index: Index in which the element is to be inserted
        :param value: Value to be inserted into the list
        """
        self._payload.insert(index, _convert_to_json_field(value))

    def pop(self, index: SupportsIndex = -1) -> _Node:
        """
        :param index: Index of the element to be removed from the list
        :return: Removed element at the index
        """
        return self._wrap(self._payload.pop(index))

    def __setitem__(self, key: SupportsIndex, value: object) -> None:  # too annoying to support
        if isinstance(key, slice): raise TypeError("slice assignment is not supported")
        self._payload[key] = _convert_to_json_field(value)

    def __delitem__(self, key: SupportsIndex | slice) -> None:
        del self._payload[key]

@overload
def _wrap_value(value: _JSONObject | _JSONArray, mutable: bool) -> _DictView | _ListView: ...
@overload
def _wrap_value(value: _JSONValue, mutable: bool) -> _Simple | _DictView | _ListView: ...
def _wrap_value(value: _JSONValue, mutable: bool) -> _Simple | _DictView | _ListView:  # specialized wrappers
    if isinstance(value, dict): return _MutableDictView(value) if mutable else _DictView(value)
    if isinstance(value, list): return _MutableListView(value) if mutable else _ListView(value)
    return value


class _FileMixin(_ContainerView[_P]):  # Mixins must be declared first in subclasses
    def __init__(self, path: str | Path, encoding: str = FILE_ENCODING) -> None:
        """
        :param path: Path of where the JSON resource will be loaded or saved (if supported)
        :param encoding: Text encoding of the file
        """
        super().__init__(self._BASE_CONTAINER())  # internal container starts as a plain dict or list
        self._path: Path = Path(path)
        self._encoding: str = encoding

    @property
    def path(self) -> Path:
        """
        :return: Path of where the JSON resource will be loaded or saved (if supported)
        """
        return self._path

    def load(self) -> Self:
        """
        Reads the JSON resource from the file path

        The underlying container are overwritten with the contents of the loaded JSON.

        :raises FileNotFoundError: if the file is missing
        :raises ValueError: invalid JSON
        """
        with self._path.open("r", encoding = self._encoding) as file:
            data: Any = json.load(file, parse_constant = _raise_float_constant)
        if type(data) is not self._BASE_CONTAINER:
            raise ValueError(f"loaded JSON type mismatch, expected: {self._BASE_CONTAINER.__name__},"
                             f" received: {type(data).__name__}, path: {self._path}")
        self._payload = data
        return self


class _MutableFileMixin(_FileMixin[_P]):
    _TEMP_FILE_EXT: str = ".ext"

    def save(self, *, indent: Optional[int] = 2) -> None:
        """
        Writes a uniquely-named temp file beside the target, flushes it to disk, then swaps it into
        place with os.replace(). A failure at any point leaves the original file intact.
        Saving a wrapper that was never loaded overwrites the file with an empty {} / [].

        :param indent: JSON indentation, or None for compact output
        """
        text: str = json.dumps(self._payload, indent = indent, ensure_ascii = False, allow_nan = False)
        fd, tmp_name = make_temp(dir = self._path.parent, prefix = f"{self._path.name}.", suffix = self._TEMP_FILE_EXT)
        tmp: Path = Path(tmp_name)
        try:  # attempt to write to the temp file
            with os.fdopen(fd, "w", encoding = self._encoding, newline = "\n") as file:
                file.write(text)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())  # attempt to force it to disk
            try:
                shutil.copymode(self._path, tmp)  # `mkstemp` file permissions are not the same as original's
            except OSError:
                pass
            os.replace(tmp, self._path)  # move the temp file onto the original
        except BaseException:
            tmp.unlink(missing_ok = True)
            raise  # cleanup and re-raise


# Exposed JSON wrapper classes
class ReadOnlyDictFile(_FileMixin[_JSONObject], _DictView): ...
class ReadOnlyListFile(_FileMixin[_JSONArray], _ListView): ...
class MutableDictFile(_MutableFileMixin[_JSONObject], _MutableDictView): ...
class MutableListFile(_MutableFileMixin[_JSONArray], _MutableListView): ...

def _invalid_root_err(root: type) -> TypeError:
    return TypeError(f"JSON root must be dict or list, got {root.__name__!r}")

# Entry-point functions to the wrapper classes

@overload
def read_json(path: str | Path, root: type[_JSONObject], encoding: str = ...) -> ReadOnlyDictFile: ...
@overload
def read_json(path: str | Path, root: type[_JSONArray], encoding: str = ...) -> ReadOnlyListFile: ...
def read_json(path: str | Path, root: type, encoding: str = FILE_ENCODING) -> ReadOnlyDictFile | ReadOnlyListFile:
    if root is dict: return ReadOnlyDictFile(path, encoding)
    if root is list: return ReadOnlyListFile(path, encoding)
    raise _invalid_root_err(root)

@overload
def edit_json(path: str | Path, root: type[_JSONObject], encoding: str = ...) -> MutableDictFile: ...
@overload
def edit_json(path: str | Path, root: type[_JSONArray], encoding: str = ...) -> MutableListFile: ...
def edit_json(path: str | Path, root: type, encoding: str = FILE_ENCODING) -> MutableDictFile | MutableListFile:
    if root is dict: return MutableDictFile(path, encoding)
    if root is list: return MutableListFile(path, encoding)
    raise _invalid_root_err(root)
