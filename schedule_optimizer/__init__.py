"""
BTC-R Schedule Optimization System
Comprehensive behavioral therapy center scheduling with intelligent optimization
"""

from .models import (
    Client, Staff, Session, WeeklySchedule,
    StaffRole, SessionType, DayOfWeek, OptimizationConfig
)
from .optimizer import ScheduleOptimizer
from .constraints import ConstraintValidator, ITPSchedulingLogic, BreakCoverageCoordinator
from .generator import ScheduleGenerator, ExcelExporter
from .analytics import ScheduleAnalytics

__version__ = "1.0.0"
__author__ = "BTC-R Optimization Team"

__all__ = [
    'Client',
    'Staff',
    'Session',
    'WeeklySchedule',
    'StaffRole',
    'SessionType',
    'DayOfWeek',
    'OptimizationConfig',
    'ScheduleOptimizer',
    'ConstraintValidator',
    'ITPSchedulingLogic',
    'BreakCoverageCoordinator',
    'ScheduleGenerator',
    'ExcelExporter',
    'ScheduleAnalytics',
]
