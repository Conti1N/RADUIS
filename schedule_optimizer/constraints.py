"""
BTC-R Schedule Optimization - Constraint Management
Implements hard and soft constraints for schedule feasibility and quality
"""

from typing import List, Tuple, Optional
from datetime import datetime, time, timedelta
from models import (
    Session, Staff, Client, WeeklySchedule, ScheduleConstraint,
    SessionType, StaffRole, DayOfWeek, OptimizationConfig
)


class ConstraintValidator:
    """Validates scheduling constraints"""

    def __init__(self, config: OptimizationConfig):
        self.config = config
        self.violations = []

    def validate_session(self, session: Session, schedule: WeeklySchedule,
                        staff: Staff, client: Optional[Client] = None) -> Tuple[bool, List[str]]:
        """
        Validate if a session can be scheduled
        Returns: (is_valid, list_of_violations)
        """
        violations = []

        # Hard constraints (must pass)
        hard_valid, hard_violations = self._check_hard_constraints(
            session, schedule, staff, client
        )
        violations.extend(hard_violations)

        if not hard_valid:
            return False, violations

        # Soft constraints (warnings only)
        soft_violations = self._check_soft_constraints(session, schedule, staff, client)
        violations.extend(soft_violations)

        return True, violations

    def _check_hard_constraints(self, session: Session, schedule: WeeklySchedule,
                                staff: Staff, client: Optional[Client]) -> Tuple[bool, List[str]]:
        """Check constraints that cannot be violated"""
        violations = []

        # 1. No double-booking staff
        if self._staff_has_conflict(session, schedule, staff.id):
            violations.append(f"HARD: Staff {staff.name} already scheduled at {session.start_time}")
            return False, violations

        # 2. No double-booking client
        if client and self._client_has_conflict(session, schedule, client.id):
            violations.append(f"HARD: Client {client.name} already scheduled at {session.start_time}")
            return False, violations

        # 3. Staff must be certified for session type
        if session.session_type not in staff.certifications:
            violations.append(f"HARD: Staff {staff.name} not certified for {session.session_type.value}")
            return False, violations

        # 4. Staff must be available at session time
        if not self._check_staff_availability(session, staff):
            violations.append(f"HARD: Staff {staff.name} not available at {session.start_time}")
            return False, violations

        # 5. Client cannot be scheduled during school hours (except CCC)
        if client and session.session_type != SessionType.CCC:
            if self._is_during_school_hours(session, client):
                violations.append(f"HARD: Client {client.name} in school at {session.start_time}")
                return False, violations

        # 6. Break coverage must overlap with service sessions
        if session.session_type == SessionType.BREAK_COVERAGE:
            if not self._has_concurrent_service_session(session, schedule):
                violations.append(f"HARD: Break coverage at {session.start_time} has no concurrent session")
                return False, violations

        # 7. BCBA supervision ratio
        if staff.role == StaffRole.BCBA:
            bcba_sessions = len(schedule.get_staff_sessions(staff.id))
            if bcba_sessions >= self.config.max_bcba_client_ratio:
                violations.append(f"HARD: BCBA {staff.name} at max client ratio")
                return False, violations

        return len(violations) == 0, violations

    def _check_soft_constraints(self, session: Session, schedule: WeeklySchedule,
                               staff: Staff, client: Optional[Client]) -> List[str]:
        """Check constraints that should be minimized but can be violated"""
        violations = []

        # 1. Prefer consistent staff-client pairings
        if client and client.preferred_staff:
            if staff.id not in client.preferred_staff:
                violations.append(f"SOFT: Staff {staff.name} not preferred for client {client.name}")

        # 2. Minimize travel (geographic clustering)
        if client and staff.home_location:
            if not self._is_geographically_optimal(session, staff, client, schedule):
                violations.append(f"SOFT: Geographic suboptimal for {staff.name} to {client.school}")

        # 3. Avoid scheduling gaps in staff day
        if self._creates_schedule_gap(session, schedule, staff.id):
            violations.append(f"SOFT: Creates gap in {staff.name}'s schedule")

        # 4. Balance workload across week
        daily_hours = self._get_staff_daily_hours(schedule, staff.id, session.date.weekday())
        if daily_hours > 8:
            violations.append(f"SOFT: {staff.name} over 8 hours on this day")

        # 5. Prefer standard start times
        if session.start_time not in self.config.preferred_session_start_times:
            violations.append(f"SOFT: Non-standard start time {session.start_time}")

        return violations

    def _staff_has_conflict(self, session: Session, schedule: WeeklySchedule, staff_id: str) -> bool:
        """Check if staff has conflicting session"""
        staff_sessions = schedule.get_staff_sessions(staff_id)
        for existing in staff_sessions:
            if session.conflicts_with(existing):
                return True
        return False

    def _client_has_conflict(self, session: Session, schedule: WeeklySchedule, client_id: str) -> bool:
        """Check if client has conflicting session"""
        client_sessions = schedule.get_client_sessions(client_id)
        for existing in client_sessions:
            if session.conflicts_with(existing):
                return True
        return False

    def _check_staff_availability(self, session: Session, staff: Staff) -> bool:
        """Check if staff is available for session time"""
        if not session.date or not session.start_time or not session.end_time:
            return False

        day = DayOfWeek(session.date.weekday())
        if day not in staff.availability:
            return False

        for avail_start, avail_end in staff.availability[day]:
            if avail_start <= session.start_time and session.end_time <= avail_end:
                return True

        return False

    def _is_during_school_hours(self, session: Session, client: Client) -> bool:
        """Check if session conflicts with school hours"""
        if not session.start_time or not session.end_time:
            return False

        # Weekend check
        if session.date.weekday() >= 5:  # Saturday or Sunday
            return False

        return (session.start_time < client.school_end_time and
                session.end_time > client.school_start_time)

    def _has_concurrent_service_session(self, break_session: Session, schedule: WeeklySchedule) -> bool:
        """Check if there's a service session during break coverage time"""
        for session in schedule.sessions:
            if session.session_type == SessionType.ONE_ON_ONE:
                if (session.date == break_session.date and
                    session.start_time <= break_session.start_time and
                    session.end_time >= break_session.end_time):
                    return True
        return False

    def _is_geographically_optimal(self, session: Session, staff: Staff,
                                  client: Client, schedule: WeeklySchedule) -> bool:
        """Check if session is geographically sensible"""
        # If staff has multiple sessions same day, they should be at same/nearby schools
        day_sessions = [s for s in schedule.get_staff_sessions(staff.id)
                       if s.date == session.date]

        if len(day_sessions) == 0:
            return True

        # Simple heuristic: all sessions should be at same school location
        for other_session in day_sessions:
            if other_session.location and other_session.location != client.school:
                return False

        return True

    def _creates_schedule_gap(self, session: Session, schedule: WeeklySchedule, staff_id: str) -> bool:
        """Check if session creates gap in staff schedule"""
        day_sessions = [s for s in schedule.get_staff_sessions(staff_id)
                       if s.date == session.date]

        if len(day_sessions) < 2:
            return False

        all_sessions = sorted(day_sessions + [session], key=lambda x: x.start_time)

        for i in range(len(all_sessions) - 1):
            gap = self._calculate_gap_minutes(all_sessions[i], all_sessions[i + 1])
            if gap > 60:  # More than 1 hour gap
                return True

        return False

    def _calculate_gap_minutes(self, session1: Session, session2: Session) -> int:
        """Calculate gap between two sessions in minutes"""
        end1 = datetime.combine(datetime.today(), session1.end_time)
        start2 = datetime.combine(datetime.today(), session2.start_time)
        delta = start2 - end1
        return delta.total_seconds() / 60

    def _get_staff_daily_hours(self, schedule: WeeklySchedule, staff_id: str, weekday: int) -> float:
        """Get total hours for staff on specific day"""
        sessions = [s for s in schedule.get_staff_sessions(staff_id)
                   if s.date.weekday() == weekday]
        return sum(s.duration_hours for s in sessions)


class ITPSchedulingLogic:
    """
    Implements the intelligent ITP scheduling logic:
    - ITPs are flexible hour allocation tools for Level 1 CMs
    - Priority: Direct client work (1v1, O&D) > ITP work
    - ITPs fill gaps when client work unavailable
    """

    def __init__(self, config: OptimizationConfig):
        self.config = config

    def should_schedule_itp(self, staff: Staff, schedule: WeeklySchedule,
                           available_client_work: int) -> bool:
        """
        Determine if ITP should be scheduled for staff member

        Logic:
        - If client work available → prioritize that first
        - If staff below minimum hours AND no client work → schedule ITP
        - If staff near target hours → skip ITP
        """
        if staff.role not in [StaffRole.LEVEL_1_CM, StaffRole.CASE_MANAGER]:
            return False

        current_hours = schedule.calculate_staff_hours(staff.id)['total']
        utilization = current_hours / staff.min_weekly_hours if staff.min_weekly_hours > 0 else 1.0

        # Priority 1: If significant client work available, skip ITP
        if available_client_work > 5:
            return False

        # Priority 2: If staff under-utilized, add ITP
        if utilization < self.config.itp_priority_threshold:
            return True

        # Priority 3: If staff between threshold and target, moderate ITP
        if utilization < 0.70:
            return available_client_work < 3

        # Staff adequately utilized
        return False

    def calculate_itp_hours_needed(self, staff: Staff, schedule: WeeklySchedule) -> float:
        """Calculate how many ITP hours staff needs to reach minimum"""
        current_hours = schedule.calculate_staff_hours(staff.id)['total']
        gap = staff.min_weekly_hours - current_hours

        # ITPs typically 1 hour, return number of sessions needed
        return max(0, gap)

    def get_itp_priority(self, staff: Staff, schedule: WeeklySchedule) -> int:
        """Get priority for ITP scheduling (1-10, 10 highest)"""
        current_hours = schedule.calculate_staff_hours(staff.id)['total']
        utilization = current_hours / staff.min_weekly_hours if staff.min_weekly_hours > 0 else 1.0

        if utilization < 0.30:
            return 9  # High priority - staff critically under-utilized
        elif utilization < 0.50:
            return 7  # Medium-high priority
        elif utilization < 0.70:
            return 5  # Medium priority
        else:
            return 2  # Low priority


class BreakCoverageCoordinator:
    """Manages break coverage scheduling with precise timing"""

    def __init__(self, config: OptimizationConfig):
        self.config = config

    def schedule_break_coverage(self, schedule: WeeklySchedule,
                               staff_list: List[Staff]) -> List[Session]:
        """Generate break coverage sessions for all service sessions"""
        break_sessions = []

        # Find all 1v1 sessions that need break coverage
        service_sessions = [s for s in schedule.sessions
                          if s.session_type == SessionType.ONE_ON_ONE
                          and s.duration_hours >= 2]

        for service_session in service_sessions:
            # Calculate break time (default 2:00 PM or mid-session)
            break_time = self._calculate_break_time(service_session)

            # Find available staff for break coverage
            available_staff = self._find_break_coverage_staff(
                service_session, break_time, schedule, staff_list
            )

            if available_staff:
                break_session = Session(
                    session_type=SessionType.BREAK_COVERAGE,
                    client_id=service_session.client_id,
                    staff_id=available_staff.id,
                    date=service_session.date,
                    start_time=break_time,
                    end_time=(datetime.combine(datetime.today(), break_time) +
                             timedelta(minutes=self.config.break_duration_minutes)).time(),
                    is_billable=False,
                    priority=8
                )
                break_session.calculate_duration()
                break_sessions.append(break_session)

        return break_sessions

    def _calculate_break_time(self, session: Session) -> time:
        """Calculate optimal break time for session"""
        # Prefer standard break time if within session
        if (session.start_time <= self.config.standard_break_time and
            session.end_time > self.config.standard_break_time):
            return self.config.standard_break_time

        # Otherwise, mid-session break
        start_dt = datetime.combine(datetime.today(), session.start_time)
        end_dt = datetime.combine(datetime.today(), session.end_time)
        mid_dt = start_dt + (end_dt - start_dt) / 2
        return mid_dt.time()

    def _find_break_coverage_staff(self, service_session: Session, break_time: time,
                                   schedule: WeeklySchedule, staff_list: List[Staff]) -> Optional[Staff]:
        """Find available staff for break coverage"""
        # Exclude the staff providing the service
        available = [s for s in staff_list if s.id != service_session.staff_id]

        # Filter to those available at break time
        break_session = Session(
            date=service_session.date,
            start_time=break_time,
            end_time=(datetime.combine(datetime.today(), break_time) +
                     timedelta(minutes=self.config.break_duration_minutes)).time()
        )

        for staff in available:
            validator = ConstraintValidator(self.config)
            is_valid, _ = validator.validate_session(break_session, schedule, staff)
            if is_valid:
                return staff

        return None
