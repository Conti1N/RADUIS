"""
BTC-R Schedule Optimization - Main Optimization Engine
Implements algorithms to optimize schedule quality while respecting constraints
"""

from typing import List, Dict, Tuple, Optional
from datetime import datetime, time, timedelta
import random
from collections import defaultdict

from models import (
    Session, Staff, Client, WeeklySchedule, SessionType,
    StaffRole, DayOfWeek, OptimizationConfig
)
from constraints import (
    ConstraintValidator, ITPSchedulingLogic, BreakCoverageCoordinator
)


class ScheduleOptimizer:
    """Main optimization engine for BTC-R scheduling"""

    def __init__(self, config: OptimizationConfig):
        self.config = config
        self.validator = ConstraintValidator(config)
        self.itp_logic = ITPSchedulingLogic(config)
        self.break_coordinator = BreakCoverageCoordinator(config)

    def optimize_schedule(self, staff_list: List[Staff], client_list: List[Client],
                         week_start: datetime) -> WeeklySchedule:
        """
        Main optimization method - creates optimal weekly schedule

        Optimization priorities (from analysis):
        1. Distribute CM workload (fix Maryan Abdi bottleneck)
        2. Balance staff utilization (fix 7 sessions vs 1 session disparity)
        3. Maximize billable hours
        4. Geographic clustering by school
        5. ITP flexible scheduling
        6. Break coverage coordination
        """
        schedule = WeeklySchedule(
            week_start_date=week_start,
            staff=staff_list,
            clients=client_list
        )

        # Phase 1: Schedule high-priority direct services
        self._schedule_direct_services(schedule, staff_list, client_list)

        # Phase 2: Schedule family training (improve completion rates)
        self._schedule_family_training(schedule, staff_list, client_list)

        # Phase 3: Schedule CCC meetings (distribute across CMs)
        self._schedule_ccc_meetings(schedule, staff_list, client_list)

        # Phase 4: Add break coverage
        self._add_break_coverage(schedule, staff_list)

        # Phase 5: Schedule BCBA supervision
        self._schedule_bcba_supervision(schedule, staff_list, client_list)

        # Phase 6: Schedule ITPs (flexible hour allocation)
        self._schedule_itps_strategically(schedule, staff_list, client_list)

        # Phase 7: Fill remaining capacity with group therapy
        self._schedule_group_therapy(schedule, staff_list, client_list)

        # Phase 8: Balance and optimize
        self._balance_staff_workload(schedule, staff_list, client_list)

        return schedule

    def _schedule_direct_services(self, schedule: WeeklySchedule,
                                  staff_list: List[Staff], client_list: List[Client]):
        """
        Schedule 1v1 and O&D sessions - highest priority billable services
        Implements geographic clustering and staff-client consistency
        """
        # Group clients by school for geographic optimization
        clients_by_school = defaultdict(list)
        for client in client_list:
            clients_by_school[client.school].append(client)

        # Process each school cluster
        for school, school_clients in clients_by_school.items():
            # Find staff who can serve this school efficiently
            available_staff = self._get_staff_for_school(staff_list, school)

            for client in school_clients:
                # Schedule required 1v1 sessions
                one_on_one_hours = client.service_requirements.get(SessionType.ONE_ON_ONE, 0)
                self._schedule_client_sessions(
                    schedule, client, SessionType.ONE_ON_ONE,
                    one_on_one_hours, available_staff
                )

                # Schedule required O&D sessions
                od_hours = client.service_requirements.get(SessionType.OBSERVATION_DOC, 0)
                self._schedule_client_sessions(
                    schedule, client, SessionType.OBSERVATION_DOC,
                    od_hours, available_staff
                )

    def _schedule_client_sessions(self, schedule: WeeklySchedule, client: Client,
                                  session_type: SessionType, total_hours: float,
                                  available_staff: List[Staff]):
        """Schedule multiple sessions for a client across the week"""
        if total_hours <= 0:
            return

        # Determine session lengths (prefer 2-3 hour blocks)
        sessions_needed = []
        remaining = total_hours
        while remaining > 0:
            session_length = min(3.0, max(2.0, remaining))
            sessions_needed.append(session_length)
            remaining -= session_length

        # Prefer consistent staff for this client
        preferred_staff = self._get_preferred_staff(client, available_staff, session_type)

        # Schedule across different days
        days_to_schedule = [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY,
                           DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]

        for i, session_duration in enumerate(sessions_needed):
            day = days_to_schedule[i % len(days_to_schedule)]
            session_date = schedule.week_start_date + timedelta(days=day.value)

            # Try preferred staff first, then others
            staff_to_try = preferred_staff + [s for s in available_staff if s not in preferred_staff]

            for staff in staff_to_try:
                # Find optimal time slot
                time_slot = self._find_optimal_time_slot(
                    schedule, staff, client, session_date, session_duration
                )

                if time_slot:
                    session = Session(
                        session_type=session_type,
                        client_id=client.id,
                        staff_id=staff.id,
                        date=session_date,
                        start_time=time_slot[0],
                        end_time=time_slot[1],
                        is_billable=True,
                        location=client.school,
                        priority=10  # Highest priority
                    )
                    session.calculate_duration()

                    is_valid, violations = self.validator.validate_session(
                        session, schedule, staff, client
                    )

                    if is_valid:
                        schedule.add_session(session)
                        break

    def _schedule_family_training(self, schedule: WeeklySchedule,
                                  staff_list: List[Staff], client_list: List[Client]):
        """
        Schedule family training with flexibility to improve completion rates
        Offer evening and weekend options
        """
        # Get CMs and lead therapists who can do family training
        ft_staff = [s for s in staff_list if SessionType.FAMILY_TRAINING in s.certifications]

        # Schedule family training for each client (biweekly pattern)
        for i, client in enumerate(client_list):
            # Alternate weeks for different families
            if i % 2 == 0:
                # Schedule in first half of week
                day = DayOfWeek.TUESDAY
            else:
                # Schedule in second half of week
                day = DayOfWeek.THURSDAY

            session_date = schedule.week_start_date + timedelta(days=day.value)

            # Prefer evening times (5-6 PM) for family availability
            preferred_times = [time(17, 0), time(17, 30), time(18, 0), time(16, 30)]

            for start_time in preferred_times:
                end_time = (datetime.combine(datetime.today(), start_time) +
                           timedelta(hours=1)).time()

                # Find available staff
                for staff in ft_staff:
                    session = Session(
                        session_type=SessionType.FAMILY_TRAINING,
                        client_id=client.id,
                        staff_id=staff.id,
                        date=session_date,
                        start_time=start_time,
                        end_time=end_time,
                        is_billable=True,
                        location="BTC-R or Virtual",
                        priority=8
                    )
                    session.calculate_duration()

                    is_valid, _ = self.validator.validate_session(session, schedule, staff, client)
                    if is_valid:
                        schedule.add_session(session)
                        break
                else:
                    continue
                break

    def _schedule_ccc_meetings(self, schedule: WeeklySchedule,
                              staff_list: List[Staff], client_list: List[Client]):
        """
        Schedule CCC meetings - CRITICAL FIX: Distribute across CMs
        Analysis identified Maryan Abdi bottleneck - balance workload
        """
        # Get all case managers
        case_managers = [s for s in staff_list
                        if s.role in [StaffRole.CASE_MANAGER, StaffRole.LEVEL_1_CM]]

        if not case_managers:
            return

        # Sort CMs by current caseload (ascending) to balance
        cm_workload = {cm.id: len(schedule.get_staff_sessions(cm.id)) for cm in case_managers}
        sorted_cms = sorted(case_managers, key=lambda cm: cm_workload[cm.id])

        # Schedule CCC meetings (monthly, so about 1/4 of clients per week)
        clients_needing_ccc = client_list[::4]  # Every 4th client

        cm_index = 0
        for client in clients_needing_ccc:
            # Round-robin CM assignment for load balancing
            cm = sorted_cms[cm_index % len(sorted_cms)]
            cm_index += 1

            # Schedule during school hours (morning preferred)
            day = DayOfWeek.WEDNESDAY  # Mid-week for school availability
            session_date = schedule.week_start_date + timedelta(days=day.value)

            start_time = time(10, 0)  # School staff availability
            end_time = time(11, 0)

            session = Session(
                session_type=SessionType.CCC,
                client_id=client.id,
                staff_id=cm.id,
                date=session_date,
                start_time=start_time,
                end_time=end_time,
                is_billable=False,  # Billed to school district separately
                location=client.school,
                priority=9
            )
            session.calculate_duration()

            is_valid, _ = self.validator.validate_session(session, schedule, cm, client)
            if is_valid:
                schedule.add_session(session)

    def _add_break_coverage(self, schedule: WeeklySchedule, staff_list: List[Staff]):
        """Add break coverage using coordinator"""
        break_sessions = self.break_coordinator.schedule_break_coverage(schedule, staff_list)
        for session in break_sessions:
            schedule.add_session(session)

    def _schedule_bcba_supervision(self, schedule: WeeklySchedule,
                                   staff_list: List[Staff], client_list: List[Client]):
        """Schedule BCBA supervision efficiently"""
        bcbas = [s for s in staff_list if s.role == StaffRole.BCBA]
        if not bcbas:
            return

        bcba = bcbas[0]  # Primary BCBA

        # Schedule supervision blocks (2 per day, covering multiple clients)
        days = [DayOfWeek.MONDAY, DayOfWeek.TUESDAY, DayOfWeek.WEDNESDAY,
               DayOfWeek.THURSDAY, DayOfWeek.FRIDAY]

        for day in days:
            session_date = schedule.week_start_date + timedelta(days=day.value)

            # Morning supervision block
            session = Session(
                session_type=SessionType.BCBA_SUPERVISION,
                staff_id=bcba.id,
                date=session_date,
                start_time=time(10, 0),
                end_time=time(12, 0),
                is_billable=True,
                priority=7
            )
            session.calculate_duration()
            schedule.add_session(session)

            # Afternoon supervision block
            session = Session(
                session_type=SessionType.BCBA_SUPERVISION,
                staff_id=bcba.id,
                date=session_date,
                start_time=time(14, 30),
                end_time=time(16, 0),
                is_billable=True,
                priority=7
            )
            session.calculate_duration()
            schedule.add_session(session)

    def _schedule_itps_strategically(self, schedule: WeeklySchedule,
                                     staff_list: List[Staff], client_list: List[Client]):
        """
        CRITICAL: Implement ITP flexible scheduling logic
        ITPs fill gaps for Level 1 CMs when client work unavailable
        """
        level1_cms = [s for s in staff_list if s.role == StaffRole.LEVEL_1_CM]

        for cm in level1_cms:
            current_hours = schedule.calculate_staff_hours(cm.id)['total']

            # Calculate available direct client work
            available_client_work = self._estimate_available_client_work(schedule, cm)

            # Should we schedule ITP?
            if self.itp_logic.should_schedule_itp(cm, schedule, available_client_work):
                itp_hours_needed = self.itp_logic.calculate_itp_hours_needed(cm, schedule)

                # Schedule ITP sessions to fill the gap
                sessions_to_add = int(itp_hours_needed)
                for i in range(min(sessions_to_add, 5)):  # Max 5 ITPs per week
                    day = DayOfWeek((i + 1) % 5)  # Spread across week
                    session_date = schedule.week_start_date + timedelta(days=day.value)

                    # Morning slot (before direct services)
                    start_time = time(10, 0)
                    end_time = time(11, 0)

                    session = Session(
                        session_type=SessionType.ITP,
                        staff_id=cm.id,
                        date=session_date,
                        start_time=start_time,
                        end_time=end_time,
                        is_billable=False,
                        priority=self.itp_logic.get_itp_priority(cm, schedule)
                    )
                    session.calculate_duration()

                    is_valid, _ = self.validator.validate_session(session, schedule, cm)
                    if is_valid:
                        schedule.add_session(session)

    def _schedule_group_therapy(self, schedule: WeeklySchedule,
                               staff_list: List[Staff], client_list: List[Client]):
        """Schedule group therapy sessions"""
        # Schedule 2-3 group sessions per week
        days = [DayOfWeek.TUESDAY, DayOfWeek.THURSDAY]

        for day in days:
            session_date = schedule.week_start_date + timedelta(days=day.value)

            # Find available facilitator
            facilitators = [s for s in staff_list
                          if SessionType.GROUP_THERAPY in s.certifications]

            for staff in facilitators:
                session = Session(
                    session_type=SessionType.GROUP_THERAPY,
                    staff_id=staff.id,
                    date=session_date,
                    start_time=time(15, 0),
                    end_time=time(16, 0),
                    is_billable=True,
                    priority=6
                )
                session.calculate_duration()

                is_valid, _ = self.validator.validate_session(session, schedule, staff)
                if is_valid:
                    schedule.add_session(session)
                    break

    def _balance_staff_workload(self, schedule: WeeklySchedule,
                               staff_list: List[Staff], client_list: List[Client]):
        """
        CRITICAL: Balance staff utilization
        Analysis showed disparity: some at 7 sessions, others at 1
        Target: Everyone between min and target hours
        """
        # Calculate current utilization
        staff_hours = {}
        for staff in staff_list:
            hours = schedule.calculate_staff_hours(staff.id)
            staff_hours[staff.id] = hours['total']

        # Find under-utilized staff
        under_utilized = [s for s in staff_list
                         if staff_hours.get(s.id, 0) < s.min_weekly_hours]

        # Find clients with hours remaining
        for staff in under_utilized:
            hours_needed = staff.min_weekly_hours - staff_hours.get(staff.id, 0)

            # Try to add O&D sessions (flexible assignment)
            for client in client_list:
                if hours_needed <= 0:
                    break

                # Check if we can add session
                day = DayOfWeek.FRIDAY  # Use Friday for makeup/additional
                session_date = schedule.week_start_date + timedelta(days=day.value)

                time_slot = self._find_optimal_time_slot(
                    schedule, staff, client, session_date, 2.0
                )

                if time_slot:
                    session = Session(
                        session_type=SessionType.OBSERVATION_DOC,
                        client_id=client.id,
                        staff_id=staff.id,
                        date=session_date,
                        start_time=time_slot[0],
                        end_time=time_slot[1],
                        is_billable=True,
                        location=client.school,
                        priority=6
                    )
                    session.calculate_duration()

                    is_valid, _ = self.validator.validate_session(
                        session, schedule, staff, client
                    )

                    if is_valid:
                        schedule.add_session(session)
                        hours_needed -= session.duration_hours

    # Helper methods

    def _get_staff_for_school(self, staff_list: List[Staff], school: str) -> List[Staff]:
        """Get staff who can efficiently serve a school"""
        # For now, return all direct service staff
        # In production, would filter by proximity/home location
        return [s for s in staff_list
                if SessionType.ONE_ON_ONE in s.certifications]

    def _get_preferred_staff(self, client: Client, available_staff: List[Staff],
                            session_type: SessionType) -> List[Staff]:
        """Get preferred staff for client"""
        if client.preferred_staff:
            return [s for s in available_staff if s.id in client.preferred_staff]
        return available_staff[:3]  # Return top 3 available

    def _find_optimal_time_slot(self, schedule: WeeklySchedule, staff: Staff,
                               client: Client, date: datetime,
                               duration: float) -> Optional[Tuple[time, time]]:
        """Find optimal time slot for session"""
        # After school hours (3:00 PM - 6:00 PM preferred)
        potential_starts = [time(15, 0), time(15, 30), time(16, 0),
                           time(11, 0), time(12, 0), time(13, 0)]

        for start_time in potential_starts:
            end_time = (datetime.combine(datetime.today(), start_time) +
                       timedelta(hours=duration)).time()

            # Create test session
            test_session = Session(
                date=date,
                start_time=start_time,
                end_time=end_time,
                staff_id=staff.id,
                client_id=client.id
            )

            # Check if valid
            is_valid, _ = self.validator.validate_session(test_session, schedule, staff, client)
            if is_valid:
                return (start_time, end_time)

        return None

    def _estimate_available_client_work(self, schedule: WeeklySchedule, staff: Staff) -> int:
        """Estimate how much client work is still available"""
        # Simplified: count unscheduled client sessions
        total_client_hours = sum(c.authorized_weekly_hours for c in schedule.clients)
        scheduled_client_hours = sum(s.duration_hours for s in schedule.sessions
                                    if s.session_type in [SessionType.ONE_ON_ONE,
                                                         SessionType.OBSERVATION_DOC])

        remaining = total_client_hours - scheduled_client_hours
        return int(remaining)
