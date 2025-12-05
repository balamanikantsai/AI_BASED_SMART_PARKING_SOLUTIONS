"""Allocation Service Package."""

from .interfaces import IAllocationService
from .implementation import PostgresAllocationService

__all__ = ['IAllocationService', 'PostgresAllocationService']