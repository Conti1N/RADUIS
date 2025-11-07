"""
BTC-R Schedule Optimization - Main Example
Creates optimized schedule using actual BTC-R data from analysis
"""

from datetime import datetime, time
from models import (
    Client, Staff, StaffRole, SessionType, OptimizationConfig
)
from optimizer import ScheduleOptimizer
from generator import ScheduleGenerator, ExcelExporter
from analytics import ScheduleAnalytics


def create_btc_r_staff():
    """Create BTC-R staff roster from analysis (23 staff members)"""
    staff = []

    # Case Managers (with distributed workload)
    staff.append(Staff(
        id="cm_001",
        name="Maryan Abdi",
        role=StaffRole.CASE_MANAGER,
        min_weekly_hours=25,
        max_weekly_hours=40,
    ))

    staff.append(Staff(
        id="cm_002",
        name="Nora Ahmed CM",
        role=StaffRole.CASE_MANAGER,
        min_weekly_hours=25,
        max_weekly_hours=40,
    ))

    # Level 1 Case Managers (can do ITPs and client work)
    level1_cms = [
        "Job Esekhade",
        "Prudence Nyamayaro",
    ]

    for i, name in enumerate(level1_cms, 1):
        staff.append(Staff(
            id=f"l1cm_{i:03d}",
            name=name,
            role=StaffRole.LEVEL_1_CM,
            min_weekly_hours=25,
            max_weekly_hours=40,
        ))

    # BCBA
    staff.append(Staff(
        id="bcba_001",
        name="Dr. BCBA Supervisor",
        role=StaffRole.BCBA,
        min_weekly_hours=30,
        max_weekly_hours=40,
    ))

    # Lead Therapists (high utilization, can do family training)
    lead_therapists = [
        "Mia Geelhoed",
        "Andrew Browns",
    ]

    for i, name in enumerate(lead_therapists, 1):
        staff.append(Staff(
            id=f"lead_{i:03d}",
            name=name,
            role=StaffRole.LEAD_THERAPIST,
            min_weekly_hours=30,
            max_weekly_hours=40,
        ))

    # Line Therapists
    line_therapists = [
        "Abdirahim Adow",
        "Abdirahman Abdi",
        "Abdirahman Mohamed",
        "Adam Sheikh",
        "Aisha Aden",
        "Amina Araye",
        "Ayan Bedri",
        "Hana Adane",
        "Ismail Nur",
        "Mahmoud Weli",
        "Maria Ndawula",
        "Mohamed Al Jaali",
        "Mohamed Mohamed",
        "Sabriin Kamal",
        "Sabrin Ali",
        "Safia Abu",
        "Sulekha Mohamed",
    ]

    for i, name in enumerate(line_therapists, 1):
        staff.append(Staff(
            id=f"therapist_{i:03d}",
            name=name,
            role=StaffRole.LINE_THERAPIST,
            min_weekly_hours=20,
            max_weekly_hours=40,
        ))

    return staff


def create_btc_r_clients():
    """Create BTC-R client roster from analysis (14 learners)"""
    clients_data = [
        ("Amen Adane", "Bishop"),
        ("Andrew Monari", "Byron Intermediate"),
        ("Dylan Oseko", "Overland"),
        ("Ezaz Asbu", "Bishop"),
        ("Hisham Abdullahi", "Hoover"),
        ("Ifrah Mohamed", "RMSA"),
        ("Istahil Ali", "RMSA"),
        ("Kareem Ahmed", "RPA"),
        ("Kaysan Elmi", "Hoover"),
        ("Kiduse Zerefa", "Hoover"),
        ("Muhammad Ahmed", "Hoover"),
        ("Nassib Beyle", "Overland"),
        ("Omar Al-Huniti", "Connections"),
        ("Omar Arshan", "RPA"),
    ]

    clients = []
    for i, (name, school) in enumerate(clients_data, 1):
        clients.append(Client(
            id=f"client_{i:03d}",
            name=name,
            school=school,
            school_start_time=time(8, 0),
            school_end_time=time(15, 0),
            authorized_weekly_hours=12.0,
            service_requirements={
                SessionType.ONE_ON_ONE: 3.0,
                SessionType.OBSERVATION_DOC: 2.0,
                SessionType.GROUP_THERAPY: 1.0,
            }
        ))

    return clients


def main():
    """Main optimization workflow"""
    print("=" * 90)
    print("BTC-R SCHEDULE OPTIMIZATION SYSTEM")
    print("Comprehensive Expert-Level Schedule Optimization")
    print("=" * 90)
    print()

    # Create configuration
    config = OptimizationConfig(
        weight_staff_balance=0.25,
        weight_staff_client_consistency=0.20,
        weight_billable_hours=0.25,
        weight_geographic_clustering=0.15,
        weight_break_coverage=0.10,
        weight_avoid_gaps=0.05,
        target_billable_percentage=0.75,
        target_staff_utilization=0.80,
        max_bcba_client_ratio=14.0,
        max_cm_caseload=7,
        itp_flexible_scheduling=True,
        itp_priority_threshold=0.30,
    )

    # Create staff and clients
    print("Loading BTC-R Staff Roster...")
    staff_list = create_btc_r_staff()
    print(f"✓ Loaded {len(staff_list)} staff members")

    print("Loading BTC-R Client Roster...")
    client_list = create_btc_r_clients()
    print(f"✓ Loaded {len(client_list)} clients")
    print()

    # Create optimizer
    print("Initializing Schedule Optimizer...")
    optimizer = ScheduleOptimizer(config)
    print("✓ Optimizer ready")
    print()

    # Optimize schedule for week of November 3, 2025
    week_start = datetime(2025, 11, 3)
    print(f"Generating Optimized Schedule for week of {week_start.strftime('%B %d, %Y')}...")
    print()

    optimized_schedule = optimizer.optimize_schedule(
        staff_list=staff_list,
        client_list=client_list,
        week_start=week_start
    )

    print(f"✓ Schedule generated with {len(optimized_schedule.sessions)} sessions")
    print()

    # Generate reports
    print("=" * 90)
    print("GENERATING SCHEDULE OUTPUT")
    print("=" * 90)
    print()

    generator = ScheduleGenerator(optimized_schedule)

    # Print schedule summary
    print(generator.generate_text_summary())
    print()

    # Export to CSV
    print("Exporting schedules...")
    generator.export_to_csv("btc_r_weekly_schedule.csv")
    generator.export_staff_schedules_to_csv("btc_r_staff_schedule")
    print()

    # Generate analytics report
    print("=" * 90)
    print("OPTIMIZATION ANALYSIS")
    print("=" * 90)
    print()

    analytics = ScheduleAnalytics(optimized_schedule)
    optimization_report = analytics.generate_optimization_report()
    print(optimization_report)
    print()

    # Save reports to files
    with open("btc_r_optimization_report.txt", "w") as f:
        f.write(optimization_report)
        f.write("\n\n")
        f.write(generator.generate_text_summary())

    print("=" * 90)
    print("OPTIMIZATION COMPLETE")
    print("=" * 90)
    print()
    print("Generated Files:")
    print("  • btc_r_weekly_schedule.csv - Complete weekly schedule")
    print("  • btc_r_staff_schedule_*.csv - Individual staff schedules")
    print("  • btc_r_optimization_report.txt - Detailed optimization analysis")
    print()

    # Print key improvements
    analysis = analytics.analyze_optimization_goals()
    print("KEY OPTIMIZATION IMPROVEMENTS:")
    print("-" * 90)

    cm_balance = analysis['cm_workload_distribution']['balance_score']
    print(f"1. CM Workload Balance: {cm_balance:.1f}/100")
    print(f"   Status: {analysis['cm_workload_distribution']['status']}")
    print(f"   {analysis['cm_workload_distribution']['recommendation']}")
    print()

    staff_balance = analysis['staff_utilization_balance']['balance_score']
    print(f"2. Staff Utilization Balance: {staff_balance:.1f}/100")
    print(f"   Well-utilized: {analysis['staff_utilization_balance']['well_utilized_count']} staff")
    print(f"   Under-utilized: {analysis['staff_utilization_balance']['under_utilized_count']} staff")
    print()

    billable = analysis['billable_hours_ratio']['billable_percentage']
    print(f"3. Billable Hours Ratio: {billable:.1f}% (Target: 75%)")
    print(f"   Status: {analysis['billable_hours_ratio']['status']}")
    print()

    geo_efficiency = analysis['geographic_clustering']['efficiency_score']
    print(f"4. Geographic Clustering: {geo_efficiency:.1f}/100")
    print(f"   Status: {analysis['geographic_clustering']['status']}")
    print()

    break_coverage = analysis['break_coverage_quality']['coverage_rate']
    print(f"5. Break Coverage: {break_coverage:.1f}% complete")
    print(f"   {analysis['break_coverage_quality']['sessions_needing_coverage']} sessions covered")
    print()

    family_training = analysis['family_training_scheduling']['coverage_rate']
    print(f"6. Family Training: {family_training:.1f}% of expected sessions")
    print(f"   {analysis['family_training_scheduling']['sessions_scheduled']} sessions scheduled")
    print()

    itp_score = analysis['itp_optimization']['score']
    print(f"7. ITP Strategic Usage: {itp_score:.1f}/100")
    print(f"   Status: {analysis['itp_optimization']['status']}")
    print()

    overall = analysis['overall_score']
    print("=" * 90)
    print(f"OVERALL OPTIMIZATION SCORE: {overall:.1f}/100")
    if overall >= 85:
        print("Status: ✓✓✓ EXCELLENT - Schedule meets all optimization goals")
    elif overall >= 70:
        print("Status: ✓✓ GOOD - Schedule meets most optimization goals")
    else:
        print("Status: ⚠ NEEDS IMPROVEMENT - Review recommendations above")
    print("=" * 90)


if __name__ == "__main__":
    main()
