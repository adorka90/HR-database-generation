import pandas as pd
import numpy as np
import random
from faker import Faker

# ---------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------

fake = Faker("en_GB")

START_HC = 8200
TARGET_END_HC = 6900
MONTHS = 24

START_DATE = "2024-09-01"

OUTPUT_FILE = "Workforce_Planning_Dataset.xlsx"

np.random.seed(42)
random.seed(42)

# ---------------------------------------------------
# REFERENCE DATA
# ---------------------------------------------------

countries = [
    "United Kingdom",
    "Germany",
    "France",
    "Netherlands",
    "Spain",
    "Italy",
    "Hungary"
]

business_units = [
    "Finance",
    "HR",
    "IT",
    "Sales",
    "Marketing",
    "Operations",
    "Procurement"
]

termination_reasons = [
    "Resignation",
    "Retirement",
    "Redundancy",
    "Performance",
    "Mutual Agreement"
]

terminations_weights = [0.70, 0.05, 0.10, 0.10, 0.05]

joiner_factor = {
    1: 0.50,
    2: 0.40,
    3: 0.30,
    4: 1.20,
    5: 1.20,
    6: 1.10,
    7: 1.30,
    8: 1.40,
    9: 1.20,
    10: 1.15,
    11: 0.90,
    12: 0.70,
}

# ---------------------------------------------------
# CREATE WORKFORCE PLAN
# ---------------------------------------------------

dates = pd.date_range(
    start=START_DATE,
    periods=MONTHS,
    freq="MS"
)

plan_records = []

current_hc = START_HC

for month in dates:

    beginning_hc = current_hc

    baseline_joiners = current_hc * 0.006

    joiners = round(
        baseline_joiners
        * joiner_factor[month.month]
        + np.random.normal(0, 5)
    )

    leavers = round(
        joiners
        + 100
        + np.random.normal(0, 15)
    )

    ending_hc = beginning_hc + joiners - leavers

    plan_records.append(
        {
            "Month": month,
            "Beginning_HC": beginning_hc,
            "Joiners": joiners,
            "Leavers": leavers,
            "Ending_HC": ending_hc,
        }
    )

    current_hc = ending_hc

df_plan = pd.DataFrame(plan_records)

# ---------------------------------------------------
# FORCE HC CLOSER TO TARGET
# ---------------------------------------------------

difference = (
    df_plan.iloc[-1]["Ending_HC"]
    - TARGET_END_HC
)

adjustment = round(difference / MONTHS)

df_plan["Leavers"] += adjustment

current_hc = START_HC

for idx in df_plan.index:

    beginning_hc = current_hc

    ending_hc = (
        beginning_hc
        + df_plan.loc[idx, "Joiners"]
        - df_plan.loc[idx, "Leavers"]
    )

    df_plan.loc[idx, "Beginning_HC"] = beginning_hc
    df_plan.loc[idx, "Ending_HC"] = ending_hc

    current_hc = ending_hc

# ---------------------------------------------------
# EMPLOYEE GENERATION
# ---------------------------------------------------

def generate_historical_hire_date():

    start = pd.Timestamp("2010-01-01")
    end = pd.Timestamp(START_DATE)

    days = (end - start).days

    return start + pd.Timedelta(
        days=random.randint(0, days)
    )


def generate_employee(
    emp_id,
    hire_date,
    joiner=False
):

    age = random.randint(20, 65)

    if joiner:
        service_years = 0
    else:
        service_years = round(
        (pd.Timestamp(START_DATE) - hire_date).days / 365.25,
        1
    )

    return {
        "Employee ID": emp_id,
        "First Name": fake.first_name(),
        "Last Name": fake.last_name(),
        "Gender": random.choice(
            ["Male", "Female", "Non-Binary"]
        ),
        "Age": age,
        "Age Months": age * 12,
        "Country": random.choice(countries),
        "Business Unit": random.choice(business_units),
        "FTE": random.choices(
            [0.8, 0.9, 1.0],
            weights=[5, 10, 85],
            k=1
        )[0],
        "Length of Service": service_years,
        "Months Employed": int(service_years * 12),
        "Performance Score": random.choices(
            [1, 2, 3, 4, 5],
            weights=[5, 10, 30, 35, 20],
            k=1
        )[0],
        "Engagement Score": random.choices(
            [1, 2, 3, 4, 5],
            weights=[5, 10, 20, 40, 25],
            k=1
        )[0],
        "Hire Date": hire_date,
        "Termination Date": pd.NaT,
        "Termination Reason": None,
        "Status": "Active",
    }

# ---------------------------------------------------
# ATTRITION RISK
# ---------------------------------------------------

def attrition_risk(emp):

    risk_score = 1

    # Short tenure
    if emp["Length of Service"] < 2:
        risk_score += 2

    # Sales population
    if emp["Business Unit"] == "Sales":
        risk_score += 1

    # Younger employees
    if emp["Age"] < 30:
        risk_score += 1

    # Performance impact
    if emp["Performance Score"] <= 2:
        risk_score += 2
    elif emp["Performance Score"] >= 4:
        risk_score -= 1

    # Engagement impact
    engagement = emp["Engagement Score"]

    if engagement == 1:
        risk_score += 5
    elif engagement == 2:
        risk_score += 3
    elif engagement == 3:
        risk_score += 1
    else:
        risk_score -= 1

    # Keep score within sensible bounds
    risk_score = min(
        max(risk_score, 1),
        10
    )

    return risk_score

# ---------------------------------------------------
# INITIAL POPULATION
# ---------------------------------------------------

employees = []

employee_id_counter = 1

hire_date = generate_historical_hire_date()

for _ in range(START_HC):

    employees.append(
    generate_employee(
        employee_id_counter,
        hire_date
    )
)

    employee_id_counter += 1

# ---------------------------------------------------
# OUTPUT TABLES
# ---------------------------------------------------

joiner_records = []
leaver_records = []
snapshot_records = []
monthly_hc_records = []

# ---------------------------------------------------
# PROCESS MONTHS
# ---------------------------------------------------

for _, row in df_plan.iterrows():

    month = row["Month"]

    joiners_needed = int(row["Joiners"])
    leavers_needed = int(row["Leavers"])

   # JOINERS

    for _ in range(joiners_needed):

        emp = generate_employee(
            employee_id_counter,
            month,
            joiner=True
        )

        employees.append(emp)

        joiner_records.append(
            {
                "Employee ID": employee_id_counter,
                "Join Date": month,
                "Country": emp["Country"],
                "Business Unit": emp["Business Unit"],
            }
        )

        employee_id_counter += 1

    # EMPLOYEE EVOLUTION

    for emp in employees:   

        if emp["Status"] != "Active":
            continue

        # Increase tenure
        emp["Months Employed"] += 1

        emp["Length of Service"] = round(
            emp["Months Employed"] / 12,
            1
        )

        # Increase age
        emp["Age Months"] += 1

        emp["Age"] = round(
            emp["Age Months"] / 12,
            1
        )

        # SCORE EVOLUTION

        emp["Performance Score"] = max(
            1,
            min(
                5,
                emp["Performance Score"]
                + random.choice([-1, 0, 0, 0, 1])
            ),
        )

        emp["Engagement Score"] = max(
            1,
            min(
                5,
                emp["Engagement Score"]
                + random.choice([-1, 0, 0, 1])
            ),
        )

    # LEAVER SELECTION

    active_population = [
        e for e in employees
        if e["Status"] == "Active"
    ]

    weights = [
        attrition_risk(emp)
        for emp in active_population
    ]

    selected_ids = set()

    while (
        len(selected_ids) < leavers_needed
        and len(selected_ids) < len(active_population)
    ):

        selected = random.choices(
            active_population,
            weights=weights,
            k=1
        )[0]

        selected_ids.add(
            selected["Employee ID"]
        )

    for emp in employees:
        if emp["Employee ID"] in selected_ids:

            reason = random.choices(
                termination_reasons,
                weights=terminations_weights,
                k=1
            )[0]

            emp["Status"] = "Terminated"
            emp["Termination Date"] = month
            emp["Termination Reason"] = reason

            leaver_records.append(
                {
                    "Employee ID": emp["Employee ID"],
                    "Termination Date": month,
                    "Termination Reason": reason,
                    "Country": emp["Country"],
                    "Business Unit": emp["Business Unit"],
                }
            )
    # SNAPSHOTS

    for emp in employees:

        hire_month = pd.Timestamp(
            emp["Hire Date"]
        ).replace(day=1)

        if month < hire_month:
            continue

        if pd.notna(emp["Termination Date"]):

            term_month = pd.Timestamp(
                emp["Termination Date"]
            ).replace(day=1)

            if month > term_month:
                continue

        snapshot_records.append(
            {
                "Snapshot Month": month,
                "Employee ID": emp["Employee ID"],
                "Country": emp["Country"],
                "Business Unit": emp["Business Unit"],
                "Gender": emp["Gender"],
                "Age": emp["Age"],
                "FTE": emp["FTE"],
                "Performance Score": emp["Performance Score"],
                "Engagement Score": emp["Engagement Score"],
                "Employee Status": emp["Status"],
            }
        )

    active_count = sum(
        x["Status"] == "Active"
        for x in employees
    )

    monthly_hc_records.append(
        {
            "Month": month,
            "Headcount": active_count,
        }
    )

# ---------------------------------------------------
# DATAFRAMES
# ---------------------------------------------------

df_employee_master = pd.DataFrame(employees)
df_joiners = pd.DataFrame(joiner_records)
df_leavers = pd.DataFrame(leaver_records)
df_monthly_hc = pd.DataFrame(monthly_hc_records)
df_snapshots = pd.DataFrame(snapshot_records)

# ---------------------------------------------------
# DERIVED FIELDS
# ---------------------------------------------------

df_employee_master["Age Band"] = pd.cut(
    df_employee_master["Age"],
    bins=[0, 25, 35, 45, 55, 100],
    labels=[
        "<25",
        "25-34",
        "35-44",
        "45-54",
        "55+",
    ],
)

df_employee_master["Tenure Band"] = pd.cut(
    df_employee_master["Length of Service"],
    bins=[-1, 2, 5, 10, 20, 100],
    labels=[
        "<2 Years",
        "2-5 Years",
        "5-10 Years",
        "10-20 Years",
        "20+ Years",
    ],
)

df_employee_master["Voluntary/Involuntary"] = np.where(
    df_employee_master["Termination Reason"].isin(
        ["Resignation", "Retirement"]
    ),
    "Voluntary",
    np.where(
        df_employee_master["Termination Reason"].notna(),
        "Involuntary",
        None,
    ),
)

df_snapshots["Performance Band"] = pd.cut(
    df_snapshots["Performance Score"],
    bins=[0, 2, 3, 5],
    labels=[
        "Low",
        "Medium",
        "High",
    ],
)

# ---------------------------------------------------
# VALIDATION
# ---------------------------------------------------

final_hc = (
    df_employee_master["Status"]
    .eq("Active")
    .sum()
)

print("\n=============== SUMMARY ================")
print(f"Starting HC : {START_HC:,}")
print(f"Ending HC   : {final_hc:,}")
print(f"Joiners     : {len(df_joiners):,}")
print(f"Leavers     : {len(df_leavers):,}")
print(f"Employees   : {len(df_employee_master):,}")
print(f"Snapshots   : {len(df_snapshots):,}")

# ---------------------------------------------------
# EXPORT
# ---------------------------------------------------

with pd.ExcelWriter(
    OUTPUT_FILE,
    engine="openpyxl"
) as writer:

    df_employee_master.to_excel(
        writer,
        sheet_name="Employee Master",
        index=False
    )

    df_snapshots.to_excel(
        writer,
        sheet_name="Snapshots",
        index=False
    )

    df_joiners.to_excel(
        writer,
        sheet_name="Joiners",
        index=False
    )

    df_leavers.to_excel(
        writer,
        sheet_name="Leavers",
        index=False
    )

    df_monthly_hc.to_excel(
        writer,
        sheet_name="Monthly HC",
        index=False
    )

    df_plan.to_excel(
        writer,
        sheet_name="Workforce Plan",
        index=False
    )

print(f"\nWorkbook saved: {OUTPUT_FILE}")
        