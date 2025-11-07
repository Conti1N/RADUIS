"""
BTC-R Schedule Optimization - Schedule Generation and Export
Handles export to Excel, CSV, and formatted reports
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta
import csv
from models import WeeklySchedule, Session, Staff, Client, SessionType, DayOfWeek
from collections import defaultdict


class ScheduleGenerator:
    """Generates formatted schedules for export"""

    def __init__(self, schedule: WeeklySchedule):
        self.schedule = schedule

    def to_weekly_grid(self) -> List[Dict]:
        """
        Generate weekly schedule in grid format (like original Excel)
        Returns list of rows for export
        """
        rows = []

        # Group sessions by date
        sessions_by_date = defaultdict(list)
        for session in self.schedule.sessions:
            sessions_by_date[session.date].append(session)

        # Sort each day's sessions by time
        for date in sessions_by_date:
            sessions_by_date[date].sort(key=lambda s: s.start_time)

        # Generate rows for each day
        for i in range(7):  # Monday through Sunday
            date = self.schedule.week_start_date + timedelta(days=i)
            day_name = DayOfWeek(date.weekday()).name
            day_sessions = sessions_by_date.get(date, [])

            if not day_sessions:
                # Skip empty days for cleaner export
                continue

            for session in day_sessions:
                client = self._get_client(session.client_id)
                staff = self._get_staff(session.staff_id)

                rows.append({
                    'Date': date.strftime('%Y-%m-%d'),
                    'Day': day_name,
                    'Client': client.name if client else 'N/A',
                    'Staff': staff.name if staff else 'N/A',
                    'Session Type': session.session_type.value,
                    'Start Time': session.start_time.strftime('%I:%M %p'),
                    'End Time': session.end_time.strftime('%I:%M %p'),
                    'Duration (hrs)': f"{session.duration_hours:.2f}",
                    'Billable': 'Yes' if session.is_billable else 'No',
                    'Location': session.location or 'BTC-R',
                    'Priority': session.priority,
                    'Notes': session.notes
                })

        return rows

    def to_staff_view(self) -> Dict[str, List[Dict]]:
        """
        Generate schedule organized by staff member
        Returns dict mapping staff name to their sessions
        """
        staff_schedules = {}

        for staff in self.schedule.staff:
            sessions = self.schedule.get_staff_sessions(staff.id)
            staff_data = []

            for session in sorted(sessions, key=lambda s: (s.date, s.start_time)):
                client = self._get_client(session.client_id)
                staff_data.append({
                    'Date': session.date.strftime('%Y-%m-%d'),
                    'Day': DayOfWeek(session.date.weekday()).name[:3],
                    'Time': f"{session.start_time.strftime('%I:%M %p')} - {session.end_time.strftime('%I:%M %p')}",
                    'Client': client.name if client else 'Admin',
                    'Type': session.session_type.value,
                    'Hours': f"{session.duration_hours:.2f}",
                    'Billable': '✓' if session.is_billable else '✗',
                    'Location': session.location or 'BTC-R'
                })

            # Add summary
            hours = self.schedule.calculate_staff_hours(staff.id)
            staff_data.append({
                'Date': 'TOTAL',
                'Hours': f"{hours['total']:.2f}",
                'Billable': f"{hours['billable']:.2f} ({hours['billable_percentage']:.1f}%)"
            })

            staff_schedules[staff.name] = staff_data

        return staff_schedules

    def to_client_view(self) -> Dict[str, List[Dict]]:
        """
        Generate schedule organized by client
        Returns dict mapping client name to their sessions
        """
        client_schedules = {}

        for client in self.schedule.clients:
            sessions = self.schedule.get_client_sessions(client.id)
            client_data = []

            for session in sorted(sessions, key=lambda s: (s.date, s.start_time)):
                staff = self._get_staff(session.staff_id)
                client_data.append({
                    'Date': session.date.strftime('%Y-%m-%d'),
                    'Day': DayOfWeek(session.date.weekday()).name[:3],
                    'Time': f"{session.start_time.strftime('%I:%M %p')} - {session.end_time.strftime('%I:%M %p')}",
                    'Staff': staff.name if staff else 'TBD',
                    'Type': session.session_type.value,
                    'Hours': f"{session.duration_hours:.2f}",
                    'Location': session.location or 'BTC-R'
                })

            # Add summary
            total_hours = self.schedule.calculate_client_hours(client.id)
            client_data.append({
                'Date': 'TOTAL',
                'Hours': f"{total_hours:.2f}",
                'Authorized': f"{client.authorized_weekly_hours:.2f}",
                'Utilization': f"{(total_hours/client.authorized_weekly_hours*100):.1f}%"
            })

            client_schedules[client.name] = client_data

        return client_schedules

    def to_daily_roster(self) -> Dict[str, List[Dict]]:
        """
        Generate daily roster showing all activities by day
        Useful for front desk / daily operations
        """
        daily_rosters = {}

        for i in range(7):
            date = self.schedule.week_start_date + timedelta(days=i)
            day_name = DayOfWeek(date.weekday()).name
            date_str = date.strftime('%Y-%m-%d')

            day_sessions = [s for s in self.schedule.sessions if s.date == date]
            day_sessions.sort(key=lambda s: s.start_time)

            roster = []
            for session in day_sessions:
                client = self._get_client(session.client_id)
                staff = self._get_staff(session.staff_id)

                roster.append({
                    'Time': session.start_time.strftime('%I:%M %p'),
                    'End': session.end_time.strftime('%I:%M %p'),
                    'Type': session.session_type.value,
                    'Client': client.name if client else 'N/A',
                    'Staff': staff.name if staff else 'TBD',
                    'Location': session.location or 'BTC-R',
                    'Billable': '✓' if session.is_billable else '✗'
                })

            daily_rosters[f"{day_name} {date_str}"] = roster

        return daily_rosters

    def export_to_csv(self, filename: str):
        """Export schedule to CSV file"""
        rows = self.to_weekly_grid()

        if not rows:
            print("No sessions to export")
            return

        with open(filename, 'w', newline='') as csvfile:
            fieldnames = rows[0].keys()
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            writer.writeheader()
            for row in rows:
                writer.writerow(row)

        print(f"Schedule exported to {filename}")

    def export_staff_schedules_to_csv(self, base_filename: str):
        """Export individual staff schedules to separate CSV files"""
        staff_schedules = self.to_staff_view()

        for staff_name, sessions in staff_schedules.items():
            filename = f"{base_filename}_{staff_name.replace(' ', '_')}.csv"

            with open(filename, 'w', newline='') as csvfile:
                if sessions:
                    fieldnames = sessions[0].keys()
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

                    writer.writeheader()
                    for row in sessions:
                        writer.writerow(row)

        print(f"Staff schedules exported to {base_filename}_*.csv")

    def generate_text_summary(self) -> str:
        """Generate human-readable text summary"""
        report = self.schedule.get_utilization_report()

        summary = []
        summary.append("=" * 80)
        summary.append(f"BTC-R WEEKLY SCHEDULE SUMMARY")
        summary.append(f"Week of {self.schedule.week_start_date.strftime('%B %d, %Y')}")
        summary.append("=" * 80)
        summary.append("")

        # Overall statistics
        summary.append("OVERALL STATISTICS")
        summary.append("-" * 80)
        summary.append(f"Total Sessions: {report['total_sessions']}")
        summary.append(f"Total Hours: {report['total_hours']:.2f}")
        summary.append(f"Billable Hours: {report['billable_hours']:.2f} ({report['billable_hours']/report['total_hours']*100:.1f}%)")
        summary.append("")

        # Staff utilization
        summary.append("STAFF UTILIZATION")
        summary.append("-" * 80)
        summary.append(f"{'Staff Name':<25} {'Hours':<10} {'Billable':<15} {'Utilization':<15} {'Status':<15}")
        summary.append("-" * 80)

        for staff_name, data in sorted(report['staff'].items()):
            hours = data['hours']
            status = "✓ OK" if data['meets_minimum'] else "⚠ Under"

            summary.append(
                f"{staff_name:<25} "
                f"{hours['total']:<10.2f} "
                f"{hours['billable']:.2f} ({hours['billable_percentage']:.0f}%)"[:15].ljust(15) + " "
                f"{data['utilization']:.1f}%"[:15].ljust(15) + " "
                f"{status:<15}"
            )

        summary.append("")

        # Client services
        summary.append("CLIENT SERVICES")
        summary.append("-" * 80)
        summary.append(f"{'Client Name':<25} {'Hours':<10} {'Authorized':<12} {'Utilization':<15}")
        summary.append("-" * 80)

        for client_name, data in sorted(report['clients'].items()):
            summary.append(
                f"{client_name:<25} "
                f"{data['hours']:<10.2f} "
                f"{data['authorized']:<12.2f} "
                f"{data['percentage']:.1f}%"
            )

        summary.append("")
        summary.append("=" * 80)

        return "\n".join(summary)

    def print_schedule(self):
        """Print formatted schedule to console"""
        print(self.generate_text_summary())
        print("\n")

        # Print daily rosters
        daily_rosters = self.to_daily_roster()

        for day, roster in daily_rosters.items():
            print(f"\n{day}")
            print("=" * 80)

            if not roster:
                print("No sessions scheduled")
                continue

            for session in roster:
                print(f"{session['Time']}-{session['End']} | "
                      f"{session['Type']:<12} | "
                      f"{session['Client']:<20} | "
                      f"{session['Staff']:<20} | "
                      f"{session['Location']}")

    # Helper methods

    def _get_client(self, client_id: Optional[str]) -> Optional[Client]:
        """Get client by ID"""
        if not client_id:
            return None
        for client in self.schedule.clients:
            if client.id == client_id:
                return client
        return None

    def _get_staff(self, staff_id: Optional[str]) -> Optional[Staff]:
        """Get staff by ID"""
        if not staff_id:
            return None
        for staff in self.schedule.staff:
            if staff.id == staff_id:
                return staff
        return None


class ExcelExporter:
    """Export schedules to Excel format with formatting"""

    def __init__(self, schedule: WeeklySchedule):
        self.schedule = schedule
        self.generator = ScheduleGenerator(schedule)

    def export_to_excel(self, filename: str):
        """
        Export schedule to Excel with multiple sheets
        Requires openpyxl or xlsxwriter
        """
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        except ImportError:
            print("openpyxl not installed. Install with: pip install openpyxl")
            print("Falling back to CSV export...")
            self.generator.export_to_csv(filename.replace('.xlsx', '.csv'))
            return

        wb = openpyxl.Workbook()

        # Sheet 1: Weekly Schedule
        ws1 = wb.active
        ws1.title = "Weekly Schedule"
        self._write_weekly_schedule(ws1)

        # Sheet 2: Staff View
        ws2 = wb.create_sheet("Staff View")
        self._write_staff_view(ws2)

        # Sheet 3: Client View
        ws3 = wb.create_sheet("Client View")
        self._write_client_view(ws3)

        # Sheet 4: Summary Report
        ws4 = wb.create_sheet("Summary Report")
        self._write_summary(ws4)

        wb.save(filename)
        print(f"Schedule exported to {filename}")

    def _write_weekly_schedule(self, ws):
        """Write weekly schedule grid to worksheet"""
        rows = self.generator.to_weekly_grid()

        # Header row
        headers = list(rows[0].keys()) if rows else []
        ws.append(headers)

        # Data rows
        for row in rows:
            ws.append(list(row.values()))

        # Format header
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            cell.font = Font(color="FFFFFF", bold=True)

    def _write_staff_view(self, ws):
        """Write staff schedules to worksheet"""
        staff_schedules = self.generator.to_staff_view()

        row_num = 1
        for staff_name, sessions in sorted(staff_schedules.items()):
            # Staff name header
            ws.cell(row=row_num, column=1, value=staff_name)
            ws.cell(row=row_num, column=1).font = Font(bold=True, size=14)
            row_num += 1

            # Session headers
            if sessions:
                headers = list(sessions[0].keys())
                for col_num, header in enumerate(headers, 1):
                    ws.cell(row=row_num, column=col_num, value=header)
                    ws.cell(row=row_num, column=col_num).font = Font(bold=True)
                row_num += 1

                # Session data
                for session in sessions:
                    for col_num, value in enumerate(session.values(), 1):
                        ws.cell(row=row_num, column=col_num, value=value)
                    row_num += 1

            row_num += 2  # Blank row between staff

    def _write_client_view(self, ws):
        """Write client schedules to worksheet"""
        client_schedules = self.generator.to_client_view()

        row_num = 1
        for client_name, sessions in sorted(client_schedules.items()):
            # Client name header
            ws.cell(row=row_num, column=1, value=client_name)
            ws.cell(row=row_num, column=1).font = Font(bold=True, size=14)
            row_num += 1

            # Session data
            if sessions:
                headers = list(sessions[0].keys())
                for col_num, header in enumerate(headers, 1):
                    ws.cell(row=row_num, column=col_num, value=header)
                    ws.cell(row=row_num, column=col_num).font = Font(bold=True)
                row_num += 1

                for session in sessions:
                    for col_num, value in enumerate(session.values(), 1):
                        ws.cell(row=row_num, column=col_num, value=value)
                    row_num += 1

            row_num += 2

    def _write_summary(self, ws):
        """Write summary report to worksheet"""
        summary_text = self.generator.generate_text_summary()

        row_num = 1
        for line in summary_text.split('\n'):
            ws.cell(row=row_num, column=1, value=line)
            row_num += 1
