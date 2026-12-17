# Comprehensive Homework: 02-python-deep-knowledge

[Back to Chapter](../README.md) | [Back to Book Index](../../../README.md)

## Bookstore checkpoint

Use the [guided project](../../../start.md). Give a simulated dependency a timeout. Cancel the request and verify that the number of running tasks returns to zero.

## Internals: Custom Metaclass

Write a metaclass that automatically adds logging to every method of the classes that use it.
**Implement in** [`hw_internals.py`](hw_internals.py)

## Async: Custom Event Loop

Use generators to simulate a miniature async event loop that schedules and runs coroutines.
**Implement in** [`hw_async.py`](hw_async.py)

## Patterns: Exponential Backoff

Create a retry decorator that implements exponential backoff and jitter for transient network failures.
**Implement in** [`hw_patterns.py`](hw_patterns.py)

## Tooling: Mock pyproject.toml Setup

Write a Python script that generates a valid `pyproject.toml` file dynamically given a dictionary of dependencies.
**Implement in** [`hw_packaging.py`](hw_packaging.py)

## Internals: Mini-ORM (Descriptors + Metaclass)

Build a miniature ORM where typed fields (`StringField`, `IntField`) use the descriptor protocol for validated attribute access, and a metaclass gathers the declared fields off each `Model` subclass.
**Implement in** [`custom_orm.py`](custom_orm.py)
