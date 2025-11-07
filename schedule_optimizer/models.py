"""
BTC-R Schedule Optimization - Data Models
Comprehensive data structures for clients, staff, sessions, and constraints
"""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from enum import Enum
from typing import List, Optional, Set, Dict
import uuid


class StaffRole(Enum):
    """Staff role classifications"""
    LINE_THERAPIST = "Line Therapist"
    CASE_MANAGER = "Case Manager"
    LEVEL_1_CM = "Level 1 Case Manager"
    BCBA = "BCBA"
    BCABA = "BCaBA"
    LEAD_THERAPIST = "Lead Therapist"


class SessionType(Enum):
    """Service type classifications"""
    ONE_ON_ONE = "1v1"
    OBSERVATION_DOC = "O&D"
    BREAK_COVERAGE = "Break Coverage"
    ITP = "ITP"
    CCC = "CCC"
    FAMILY_TRAINING = "F.T"
    GROUP_THERAPY = "Group Therapy"
    BCBA_SUPERVISION = "BCBA"
    QSP = "QSP"


class DayOfWeek(Enum):
    """Days of the week"""
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


@dataclass
class Client:
    """Represents a learner/client in the program"""
    id: str
    name: str
    school: str
    team: Optional[str] = None
    school_start_time: time = time(8, 0)
    school_end_time: time = time(15, 0)
    authorized_weekly_hours: float = 12.0
    preferred_staff: List[str] = field(default_factory=list)
    service_requirements: Dict[SessionType, float] = field(default_factory=dict)

    def __post_init__(self):
        if not self.service_requirements:
            # Default service requirements (weekly hours)
            self.service_requirements = {
                SessionType.ONE_ON_ONE: 3.0,
                SessionType.OBSERVATION_DOC: 2.0,
                SessionType.GROUP_THERAPY: 1.0,
            }


@dataclass
class Staff:
    """Represents a staff member"""
    id: str
    name: str
    role: StaffRole
    certifications: Set[SessionType] = field(default_factory=set)
    max_weekly_hours: float = 40.0
    min_weekly_hours: float = 20.0
    target_billable_percentage: float = 0.75
    availability: Dict[DayOfWeek, List[tuple[time, time]]] = field(default_factory=dict)
    primary_clients: List[str] = field(default_factory=list)
    home_location: Optional[str] = None
    current_caseload: int = 0

    def __post_init__(self):
        # Default certifications based on role
        if not self.certifications:
            if self.role == StaffRole.BCBA:
                self.certifications = set(SessionType)
            elif self.role in [StaffRole.CASE_MANAGER, StaffRole.LEVEL_1_CM]:
                self.certifications = {
                    SessionType.ITP,
                    SessionType.CCC,
                    SessionType.FAMILY_TRAINING,
                    SessionType.OBSERVATION_DOC,
                    SessionType.ONE_ON_ONE,
                }
            else:
                self.certifications = {
                    SessionType.ONE_ON_ONE,
                    SessionType.OBSERVATION_DOC,
                    SessionType.BREAK_COVERAGE,
                    SessionType.GROUP_THERAPY,
                }

        # Default availability (Mon-Fri 9am-6pm)
        if not self.availability:
            for day in [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY,
                       DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]:
                self.availability[day] = [(time(9, 0), time(18, 0))]


@dataclass
class Session:
    """Represents a scheduled service session"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    session_type: SessionType = SessionType.ONE_ON_ONE
    client_id: Optional[str] = None
    staff_id: Optional[str] = None
    date: Optional[datetime] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    duration_hours: float = 0.0
    is_billable: bool = True
    location: Optional[str] = None
    notes: str = ""
    status: str = "scheduled"
    recurring: bool = False
    priority: int = 5  # 1-10, 10 being highest priority

    def calculate_duration(self) -> float:
        """Calculate session duration in hours"""
        if self.start_time and self.end_time:
            start = datetime.combine(datetime.today(), self.start_time)
            end = datetime.combine(datetime.today(), self.end_time)
            delta = end - start
            self.duration_hours = delta.total_seconds() / 3600
        return self.duration_hours

    def conflicts_with(self, other: 'Session') -> bool:
        """Check if this session conflicts with another"""
        if not (self.date and other.date and self.start_time and self.end_time
                and other.start_time and other.end_time):
            return False

        if self.date != other.date:
            return False

        # Check staff conflict
        if self.staff_id and other.staff_id and self.staff_id == other.staff_id:
            return self._time_overlap(other)

        # Check client conflict
        if self.client_id and other.client_id and self.client_id == other.client_id:
            return self._time_overlap(other)

        return False

    def _time_overlap(self, other: 'Session') -> bool:
        """Check if time ranges overlap"""
        return (self.start_time < other.end_time and
                self.end_time > other.start_time)


@dataclass
class ScheduleConstraint:
    """Represents a scheduling constraint"""
    name: str
    constraint_type: str  # 'hard' or 'soft'
    weight: float = 1.0  # For soft constraints
    description: str = ""


@dataclass
class WeeklySchedule:
    """Represents a complete weekly schedule"""
    week_start_date: datetime
    sessions: List[Session] = field(default_factory=list)
    staff: List[Staff] = field(default_factory=list)
    clients: List[Client] = field(default_factory=list)
    unscheduled_requirements: List[Dict] = field(default_factory=list)

    def add_session(self, session: Session) -> bool:
        """Add a session if no conflicts exist"""
        for existing in self.sessions:
            if session.conflicts_with(existing):
                return False
        self.sessions.append(session)
        return True

    def get_staff_sessions(self, staff_id: str, day: Optional[DayOfWeek] = None) -> List[Session]:
        """Get all sessions for a staff member"""
        filtered = [s for s in self.sessions if s.staff_id == staff_id]
        if day is not None:
            filtered = [s for s in filtered if s.date.weekday() == day.value]
        return sorted(filtered, key=lambda x: x.start_time)

    def get_client_sessions(self, client_id: str) -> List[Session]:
        """Get all sessions for a client"""
        return [s for s in self.sessions if s.client_id == client_id]

    def calculate_staff_hours(self, staff_id: str) -> Dict[str, float]:
        """Calculate total, billable, and non-billable hours for staff"""
        sessions = self.get_staff_sessions(staff_id)
        total = sum(s.duration_hours for s in sessions)
        billable = sum(s.duration_hours for s in sessions if s.is_billable)
        return {
            'total': total,
            'billable': billable,
            'non_billable': total - billable,
            'billable_percentage': (billable / total * 100) if total > 0 else 0
        }

    def calculate_client_hours(self, client_id: str) -> float:
        """Calculate total service hours for client"""
        sessions = self.get_client_sessions(client_id)
        return sum(s.duration_hours for s in sessions)

    def get_utilization_report(self) -> Dict:
        """Generate comprehensive utilization report"""
        staff_util = {}
        for staff in self.staff:
            hours = self.calculate_staff_hours(staff.id)
            staff_util[staff.name] = {
                'hours': hours,
                'utilization': (hours['total'] / staff.max_weekly_hours * 100)
                              if staff.max_weekly_hours > 0 else 0,
                'meets_minimum': hours['total'] >= staff.min_weekly_hours
            }

        client_util = {}
        for client in self.clients:
            hours = self.calculate_client_hours(client.id)
            client_util[client.name] = {
                'hours': hours,
                'authorized': client.authorized_weekly_hours,
                'percentage': (hours / client.authorized_weekly_hours * 100)
                             if client.authorized_weekly_hours > 0 else 0
            }

        return {
            'staff': staff_util,
            'clients': client_util,
            'total_sessions': len(self.sessions),
            'total_hours': sum(s.duration_hours for s in self.sessions),
            'billable_hours': sum(s.duration_hours for s in self.sessions if s.is_billable),
        }


@dataclass
class OptimizationConfig:
    """Configuration for schedule optimization"""
    # Optimization weights (0-1)
    weight_staff_balance: float = 0.25
    weight_staff_client_consistency: float = 0.20
    weight_billable_hours: float = 0.25
    weight_geographic_clustering: float = 0.15
    weight_break_coverage: float = 0.10
    weight_avoid_gaps: float = 0.05

    # Targets
    target_billable_percentage: float = 0.75
    target_staff_utilization: float = 0.80
    max_bcba_client_ratio: float = 14.0
    max_cm_caseload: int = 7

    # Timing preferences
    standard_break_time: time = time(14, 0)
    break_duration_minutes: int = 30
    preferred_session_start_times: List[time] = field(default_factory=lambda: [
        time(10, 0), time(11, 0), time(12, 0), time(13, 0), time(14, 30), time(15, 0)
    ])

    # ITP scheduling logic
    itp_flexible_scheduling: bool = True  # ITPs can be moved to fill hours
    itp_priority_threshold: float = 0.30  # If staff < 30% utilized, add ITP work
