"""
BTC-R Schedule Optimization - Analytics and Metrics
Provides deep insights into schedule quality and optimization opportunities
"""

from typing import List, Dict, Tuple
from collections import defaultdict
from models import WeeklySchedule, Staff, Client, SessionType, StaffRole
from datetime import datetime, timedelta


class ScheduleAnalytics:
    """Comprehensive schedule analysis and metrics"""

    def __init__(self, schedule: WeeklySchedule):
        self.schedule = schedule

    def analyze_optimization_goals(self) -> Dict:
        """
        Analyze how well the schedule meets the optimization goals
        from the comprehensive analysis
        """
        return {
            'cm_workload_distribution': self._analyze_cm_workload(),
            'staff_utilization_balance': self._analyze_staff_balance(),
            'billable_hours_ratio': self._analyze_billable_ratio(),
            'geographic_clustering': self._analyze_geographic_efficiency(),
            'break_coverage_quality': self._analyze_break_coverage(),
            'family_training_scheduling': self._analyze_family_training(),
            'itp_optimization': self._analyze_itp_usage(),
            'overall_score': 0.0  # Will be calculated
        }

    def _analyze_cm_workload(self) -> Dict:
        """Analyze Case Manager workload distribution"""
        cms = [s for s in self.schedule.staff
               if s.role in [StaffRole.CASE_MANAGER, StaffRole.LEVEL_1_CM]]

        cm_sessions = {}
        for cm in cms:
            sessions = self.schedule.get_staff_sessions(cm.id)
            cm_sessions[cm.name] = len(sessions)

        if not cm_sessions:
            return {'status': 'No CMs', 'balance_score': 0}

        values = list(cm_sessions.values())
        avg = sum(values) / len(values) if values else 0
        max_val = max(values) if values else 0
        min_val = min(values) if values else 0

        # Good balance: difference between max and min < 3 sessions
        balance_score = max(0, 100 - (max_val - min_val) * 20)

        return {
            'status': 'Balanced' if balance_score >= 80 else 'Imbalanced',
            'balance_score': balance_score,
            'workload_by_cm': cm_sessions,
            'average': avg,
            'max_sessions': max_val,
            'min_sessions': min_val,
            'recommendation': 'Good distribution' if balance_score >= 80
                            else f'Redistribute {max_val - avg:.0f} sessions from highest CM'
        }

    def _analyze_staff_balance(self) -> Dict:
        """Analyze overall staff utilization balance"""
        staff_hours = []
        under_utilized = []
        over_utilized = []
        well_utilized = []

        for staff in self.schedule.staff:
            hours = self.schedule.calculate_staff_hours(staff.id)
            utilization = (hours['total'] / staff.max_weekly_hours * 100
                          if staff.max_weekly_hours > 0 else 0)

            staff_hours.append({
                'name': staff.name,
                'hours': hours['total'],
                'utilization': utilization,
                'min_hours': staff.min_weekly_hours,
                'max_hours': staff.max_weekly_hours
            })

            if hours['total'] < staff.min_weekly_hours:
                under_utilized.append(staff.name)
            elif hours['total'] > staff.max_weekly_hours * 0.95:
                over_utilized.append(staff.name)
            else:
                well_utilized.append(staff.name)

        # Calculate balance score (higher is better)
        total_staff = len(self.schedule.staff)
        balance_score = (len(well_utilized) / total_staff * 100) if total_staff > 0 else 0

        return {
            'balance_score': balance_score,
            'well_utilized_count': len(well_utilized),
            'under_utilized_count': len(under_utilized),
            'over_utilized_count': len(over_utilized),
            'under_utilized_staff': under_utilized,
            'over_utilized_staff': over_utilized,
            'staff_details': staff_hours,
            'recommendation': self._generate_balance_recommendation(
                under_utilized, over_utilized, well_utilized
            )
        }

    def _analyze_billable_ratio(self) -> Dict:
        """Analyze billable vs non-billable hours"""
        total_hours = sum(s.duration_hours for s in self.schedule.sessions)
        billable_hours = sum(s.duration_hours for s in self.schedule.sessions
                            if s.is_billable)
        non_billable_hours = total_hours - billable_hours

        billable_percentage = (billable_hours / total_hours * 100) if total_hours > 0 else 0

        # Target: 75% billable
        target = 75.0
        score = min(100, (billable_percentage / target) * 100)

        # Breakdown by session type
        hours_by_type = defaultdict(float)
        for session in self.schedule.sessions:
            hours_by_type[session.session_type.value] += session.duration_hours

        return {
            'billable_percentage': billable_percentage,
            'billable_hours': billable_hours,
            'non_billable_hours': non_billable_hours,
            'total_hours': total_hours,
            'score': score,
            'target': target,
            'hours_by_session_type': dict(hours_by_type),
            'status': 'Excellent' if billable_percentage >= 75 else
                     'Good' if billable_percentage >= 70 else
                     'Needs Improvement',
            'recommendation': f"Increase billable hours by {target - billable_percentage:.1f}%"
                            if billable_percentage < target else "Billable ratio optimal"
        }

    def _analyze_geographic_efficiency(self) -> Dict:
        """Analyze geographic clustering of sessions"""
        # Count staff traveling to multiple locations per day
        travel_days = 0
        efficient_days = 0

        for staff in self.schedule.staff:
            for day in range(7):
                date = self.schedule.week_start_date + timedelta(days=day)
                day_sessions = [s for s in self.schedule.get_staff_sessions(staff.id)
                              if s.date == date and s.location]

                if len(day_sessions) == 0:
                    continue

                locations = set(s.location for s in day_sessions)

                if len(locations) > 1:
                    travel_days += 1
                else:
                    efficient_days += 1

        total_days = travel_days + efficient_days
        efficiency_score = (efficient_days / total_days * 100) if total_days > 0 else 100

        return {
            'efficiency_score': efficiency_score,
            'efficient_days': efficient_days,
            'travel_days': travel_days,
            'status': 'Excellent' if efficiency_score >= 90 else
                     'Good' if efficiency_score >= 75 else
                     'Needs Improvement',
            'recommendation': f"Cluster {travel_days} staff-days by school location"
                            if efficiency_score < 90 else "Geographic clustering optimal"
        }

    def _analyze_break_coverage(self) -> Dict:
        """Analyze break coverage completeness"""
        # Find all long sessions needing break coverage
        long_sessions = [s for s in self.schedule.sessions
                        if s.session_type == SessionType.ONE_ON_ONE
                        and s.duration_hours >= 2]

        # Find break coverage sessions
        break_sessions = [s for s in self.schedule.sessions
                         if s.session_type == SessionType.BREAK_COVERAGE]

        # Check coverage completeness
        coverage_rate = (len(break_sessions) / len(long_sessions) * 100
                        if long_sessions else 100)

        score = coverage_rate

        return {
            'coverage_rate': coverage_rate,
            'sessions_needing_coverage': len(long_sessions),
            'coverage_sessions_scheduled': len(break_sessions),
            'score': score,
            'status': 'Complete' if coverage_rate >= 95 else
                     'Partial' if coverage_rate >= 70 else
                     'Insufficient',
            'recommendation': f"Add {len(long_sessions) - len(break_sessions)} break coverage sessions"
                            if coverage_rate < 95 else "Break coverage complete"
        }

    def _analyze_family_training(self) -> Dict:
        """Analyze family training scheduling"""
        ft_sessions = [s for s in self.schedule.sessions
                      if s.session_type == SessionType.FAMILY_TRAINING]

        # Calculate expected (1 per client biweekly = 0.5 per week)
        expected = len(self.schedule.clients) * 0.5
        actual = len(ft_sessions)

        coverage_rate = (actual / expected * 100) if expected > 0 else 0
        score = min(100, coverage_rate)

        # Check evening availability
        evening_sessions = [s for s in ft_sessions
                          if s.start_time.hour >= 17]

        evening_percentage = (len(evening_sessions) / len(ft_sessions) * 100
                             if ft_sessions else 0)

        return {
            'sessions_scheduled': actual,
            'expected_sessions': expected,
            'coverage_rate': coverage_rate,
            'score': score,
            'evening_sessions': len(evening_sessions),
            'evening_percentage': evening_percentage,
            'status': 'Excellent' if coverage_rate >= 90 else
                     'Good' if coverage_rate >= 70 else
                     'Needs Improvement',
            'recommendation': f"Add {expected - actual:.0f} family training sessions, "
                            f"prefer evening times"
                            if coverage_rate < 90 else "Family training well scheduled"
        }

    def _analyze_itp_usage(self) -> Dict:
        """Analyze ITP scheduling optimization"""
        itp_sessions = [s for s in self.schedule.sessions
                       if s.session_type == SessionType.ITP]

        # Get Level 1 CMs
        level1_cms = [s for s in self.schedule.staff
                     if s.role == StaffRole.LEVEL_1_CM]

        # Check if ITPs were used to fill gaps
        itps_by_staff = defaultdict(int)
        for session in itp_sessions:
            staff = next((s for s in self.schedule.staff if s.id == session.staff_id), None)
            if staff:
                itps_by_staff[staff.name] += 1

        # Analyze utilization of staff with ITPs
        itp_effectiveness = []
        for staff in level1_cms:
            hours = self.schedule.calculate_staff_hours(staff.id)
            sessions = self.schedule.get_staff_sessions(staff.id)
            itp_count = len([s for s in sessions if s.session_type == SessionType.ITP])

            itp_effectiveness.append({
                'staff': staff.name,
                'total_hours': hours['total'],
                'itp_sessions': itp_count,
                'utilization': (hours['total'] / staff.min_weekly_hours * 100
                              if staff.min_weekly_hours > 0 else 0)
            })

        # Score: ITPs should be used strategically (not too many)
        total_itps = len(itp_sessions)
        total_sessions = len(self.schedule.sessions)
        itp_percentage = (total_itps / total_sessions * 100) if total_sessions > 0 else 0

        # Optimal: 10-20% ITPs
        if 10 <= itp_percentage <= 20:
            score = 100
        elif 5 <= itp_percentage <= 25:
            score = 80
        else:
            score = 60

        return {
            'itp_sessions': total_itps,
            'itp_percentage': itp_percentage,
            'score': score,
            'itps_by_staff': dict(itps_by_staff),
            'effectiveness': itp_effectiveness,
            'status': 'Optimal' if score >= 90 else
                     'Acceptable' if score >= 70 else
                     'Review Needed',
            'recommendation': 'ITP usage is strategic and balanced'
                            if score >= 90 else
                            'Adjust ITP allocation based on client service demand'
        }

    def generate_optimization_report(self) -> str:
        """Generate comprehensive optimization report"""
        analysis = self.analyze_optimization_goals()

        # Calculate overall score
        scores = [
            analysis['cm_workload_distribution']['balance_score'],
            analysis['staff_utilization_balance']['balance_score'],
            analysis['billable_hours_ratio']['score'],
            analysis['geographic_clustering']['efficiency_score'],
            analysis['break_coverage_quality']['score'],
            analysis['family_training_scheduling']['score'],
            analysis['itp_optimization']['score']
        ]
        overall_score = sum(scores) / len(scores)
        analysis['overall_score'] = overall_score

        # Generate report
        report = []
        report.append("=" * 90)
        report.append("BTC-R SCHEDULE OPTIMIZATION REPORT")
        report.append(f"Week of {self.schedule.week_start_date.strftime('%B %d, %Y')}")
        report.append("=" * 90)
        report.append("")

        report.append(f"OVERALL OPTIMIZATION SCORE: {overall_score:.1f}/100")
        report.append(f"Status: {'✓ EXCELLENT' if overall_score >= 85 else '⚠ GOOD' if overall_score >= 70 else '⚠ NEEDS IMPROVEMENT'}")
        report.append("")

        # Detailed metrics
        report.append("OPTIMIZATION METRICS")
        report.append("-" * 90)

        metrics = [
            ("1. Case Manager Workload Balance", analysis['cm_workload_distribution']),
            ("2. Staff Utilization Balance", analysis['staff_utilization_balance']),
            ("3. Billable Hours Ratio", analysis['billable_hours_ratio']),
            ("4. Geographic Clustering Efficiency", analysis['geographic_clustering']),
            ("5. Break Coverage Quality", analysis['break_coverage_quality']),
            ("6. Family Training Scheduling", analysis['family_training_scheduling']),
            ("7. ITP Strategic Usage", analysis['itp_optimization'])
        ]

        for title, data in metrics:
            score = data.get('score', data.get('balance_score', data.get('efficiency_score', 0)))
            status = data.get('status', 'N/A')
            recommendation = data.get('recommendation', 'N/A')

            report.append(f"\n{title}")
            report.append(f"  Score: {score:.1f}/100 | Status: {status}")
            report.append(f"  → {recommendation}")

        report.append("")
        report.append("=" * 90)

        # Key improvements from original analysis
        report.append("")
        report.append("KEY IMPROVEMENTS FROM ORIGINAL SCHEDULE")
        report.append("-" * 90)

        cm_data = analysis['cm_workload_distribution']
        if 'workload_by_cm' in cm_data:
            report.append(f"✓ CM Workload Distribution: {cm_data['status']}")
            for cm, sessions in cm_data['workload_by_cm'].items():
                report.append(f"  - {cm}: {sessions} sessions")

        staff_data = analysis['staff_utilization_balance']
        report.append(f"\n✓ Staff Utilization Balance:")
        report.append(f"  - Well-utilized: {staff_data['well_utilized_count']} staff")
        report.append(f"  - Under-utilized: {staff_data['under_utilized_count']} staff")
        if staff_data['under_utilized_staff']:
            report.append(f"    {', '.join(staff_data['under_utilized_staff'])}")

        billable_data = analysis['billable_hours_ratio']
        report.append(f"\n✓ Billable Hours: {billable_data['billable_percentage']:.1f}% "
                     f"(Target: {billable_data['target']}%)")

        report.append("")
        report.append("=" * 90)

        return "\n".join(report)

    def _generate_balance_recommendation(self, under: List, over: List, well: List) -> str:
        """Generate recommendation for staff balance"""
        if len(under) == 0 and len(over) == 0:
            return "Excellent balance - all staff well-utilized"

        recommendations = []
        if under:
            recommendations.append(f"Add {len(under)} staff to more client sessions")
        if over:
            recommendations.append(f"Reduce workload for {len(over)} staff")

        return "; ".join(recommendations)

    def compare_schedules(self, other_schedule: WeeklySchedule) -> Dict:
        """Compare two schedules for improvement analysis"""
        current_analysis = self.analyze_optimization_goals()
        other_analytics = ScheduleAnalytics(other_schedule)
        other_analysis = other_analytics.analyze_optimization_goals()

        comparison = {}
        metrics = ['cm_workload_distribution', 'staff_utilization_balance',
                  'billable_hours_ratio', 'geographic_clustering',
                  'break_coverage_quality', 'family_training_scheduling',
                  'itp_optimization']

        for metric in metrics:
            current_score = current_analysis[metric].get('score',
                           current_analysis[metric].get('balance_score',
                           current_analysis[metric].get('efficiency_score', 0)))

            other_score = other_analysis[metric].get('score',
                         other_analysis[metric].get('balance_score',
                         other_analysis[metric].get('efficiency_score', 0)))

            improvement = current_score - other_score

            comparison[metric] = {
                'current_score': current_score,
                'other_score': other_score,
                'improvement': improvement,
                'percentage_change': (improvement / other_score * 100) if other_score > 0 else 0
            }

        return comparison
