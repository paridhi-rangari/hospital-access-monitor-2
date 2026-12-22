"""Generate fake hospital data (staff, patients, access logs) as CSV files."""
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

SEED = 42
N_PATIENTS = 500
N_VIP = 12
N_SAME_SURNAME = 25
N_NORMAL_LOGS = 20000
SNOOP_PER_TYPE = 80   # for each of the 4 single-access snooping types
BULK_EVENTS = 4       # each bulk event = 30-60 records in one hour

random.seed(SEED)
Faker.seed(SEED)
fake = Faker("en_IN")

DEPARTMENTS = ["Cardiology", "Neurology", "Orthopedics", "Pediatrics",
               "Emergency", "Oncology", "Radiology", "General Medicine"]
SHIFT_HOURS = {"day": list(range(8, 16)),
               "evening": list(range(16, 24)),
               "night": list(range(0, 8))}
OVERTIME_HOURS = {"day": [7, 16, 17], "evening": [15, 0], "night": [23, 8]}
ACTIONS = ["view", "edit", "print", "export"]
ACTION_WEIGHTS = [80, 15, 4, 1]

OUT_DIR = Path(__file__).parent / "data"
OUT_DIR.mkdir(exist_ok=True)
START = (datetime.now() - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)


def random_time(hours):
    day = START + timedelta(days=random.randrange(30))
    return day.replace(hour=random.choice(hours),
                       minute=random.randrange(60),
                       second=random.randrange(60))


def ip_for(s):
    dept_no = DEPARTMENTS.index(s["department"]) + 1 if s["department"] in DEPARTMENTS else 9
    return f"10.{dept_no}.{s['staff_id'] // 250}.{s['staff_id'] % 250 + 1}"


def make_staff():
    roles = (["doctor"] * 18 + ["nurse"] * 28 + ["receptionist"] * 6
             + ["admin"] * 4 + ["security_officer"] * 4)
    rows = []
    for staff_id, role in enumerate(roles, start=1):
        if role in ("doctor", "nurse"):
            department = random.choice(DEPARTMENTS)
            shift = random.choice(["day", "day", "evening", "night"])
        elif role == "receptionist":
            department, shift = "Front Desk", random.choice(["day", "evening"])
        elif role == "admin":
            department, shift = "Administration", "day"
        else:
            department, shift = "Security", "day"
        first, last = fake.first_name(), fake.last_name()
        rows.append({"staff_id": staff_id, "full_name": f"{first} {last}",
                     "surname": last, "role": role,
                     "department": department, "shift": shift})
    return rows


def make_patients(staff):
    clinical_surnames = [s["surname"] for s in staff if s["role"] in ("doctor", "nurse")]
    patients = []
    for patient_id in range(1, N_PATIENTS + 1):
        patients.append({"patient_id": patient_id, "first": fake.first_name(),
                         "surname": fake.last_name(),
                         "department": random.choice(DEPARTMENTS), "is_vip": False})
    for p in random.sample(patients, N_VIP):
        p["is_vip"] = True
    non_vip = [p for p in patients if not p["is_vip"]]
    for p in random.sample(non_vip, N_SAME_SURNAME):
        p["surname"] = random.choice(clinical_surnames)   # shares a surname with a staff member
    for p in patients:
        p["full_name"] = f"{p['first']} {p['surname']}"
    return patients


def make_log(s, p, when, emergency=False, kind=""):
    return {
        "staff_id": s["staff_id"],
        "patient_id": p["patient_id"],
        "action": random.choices(ACTIONS, ACTION_WEIGHTS)[0],
        "accessed_at": when.strftime("%Y-%m-%d %H:%M:%S"),
        "ip_address": ip_for(s),
        "is_emergency": emergency,
        "snooping_label": bool(kind),
        "snooping_type": kind,
    }


def normal_logs(staff, patients):
    workers = [s for s in staff if s["role"] != "security_officer"]
    non_vip = [p for p in patients if not p["is_vip"]]
    logs = []
    for _ in range(N_NORMAL_LOGS):
        s = random.choice(workers)
        emergency = False
        if s["role"] in ("doctor", "nurse"):
            if random.random() < 0.05:   # legitimate consult in another department
                pool = [p for p in non_vip if p["department"] != s["department"]]
                emergency = random.random() < 0.4
            else:
                pool = [p for p in non_vip if p["department"] == s["department"]]
        else:
            pool = non_vip
        p = random.choice([x for x in pool if x["surname"] != s["surname"]])
        hours = OVERTIME_HOURS[s["shift"]] if random.random() < 0.03 else SHIFT_HOURS[s["shift"]]
        logs.append(make_log(s, p, random_time(hours), emergency))
    return logs


def snooping_logs(staff, patients):
    clinical = [s for s in staff if s["role"] in ("doctor", "nurse")]
    watchers = [s for s in staff if s["role"] in ("doctor", "nurse", "receptionist")]
    non_vip = [p for p in patients if not p["is_vip"]]
    vips = [p for p in patients if p["is_vip"]]
    logs = []

    for _ in range(SNOOP_PER_TYPE):   # 1. access at odd hours, outside the person's shift
        s = random.choice(watchers)
        hours = list(range(10, 15)) if s["shift"] == "night" else list(range(0, 6))
        logs.append(make_log(s, random.choice(non_vip), random_time(hours), kind="off_shift"))

    for _ in range(SNOOP_PER_TYPE):   # 2. patient from a different department
        s = random.choice(clinical)
        pool = [p for p in non_vip
                if p["department"] != s["department"] and p["surname"] != s["surname"]]
        logs.append(make_log(s, random.choice(pool),
                             random_time(SHIFT_HOURS[s["shift"]]), kind="cross_department"))

    for _ in range(SNOOP_PER_TYPE):   # 3. VIP record outside own department
        s = random.choice(clinical)
        pool = [p for p in vips if p["department"] != s["department"]]
        logs.append(make_log(s, random.choice(pool),
                             random_time(SHIFT_HOURS[s["shift"]]), kind="vip_access"))

    pairs = [(s, p) for s in clinical for p in non_vip if s["surname"] == p["surname"]]
    for _ in range(SNOOP_PER_TYPE):   # 4. patient with the same surname as the staff member
        s, p = random.choice(pairs)
        logs.append(make_log(s, p, random_time(SHIFT_HOURS[s["shift"]]), kind="same_surname"))

    for _ in range(BULK_EVENTS):      # 5. dozens of records opened within one hour
        s = random.choice(clinical)
        start = random_time(SHIFT_HOURS[s["shift"]])
        for p in random.sample(non_vip, random.randint(30, 60)):
            when = start + timedelta(seconds=random.randrange(3600))
            logs.append(make_log(s, p, when, kind="bulk_access"))
    return logs


def main():
    staff = make_staff()
    patients = make_patients(staff)
    logs = normal_logs(staff, patients) + snooping_logs(staff, patients)

    logs_df = pd.DataFrame(logs).sort_values("accessed_at", kind="stable").reset_index(drop=True)
    logs_df.insert(0, "log_id", range(1, len(logs_df) + 1))

    pd.DataFrame(staff).to_csv(OUT_DIR / "staff.csv", index=False)
    pd.DataFrame(patients)[["patient_id", "full_name", "surname", "department", "is_vip"]] \
        .to_csv(OUT_DIR / "patients.csv", index=False)
    logs_df.to_csv(OUT_DIR / "access_logs.csv", index=False)

    print(f"Staff: {len(staff)} | Patients: {len(patients)} | Access logs: {len(logs_df)}")
    print(f"Snooping share: {logs_df['snooping_label'].mean():.1%}")
    print(logs_df["snooping_type"].replace("", "normal").value_counts())


if __name__ == "__main__":
    main()