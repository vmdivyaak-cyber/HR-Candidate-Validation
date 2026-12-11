
# ============================================================
# HR CANDIDATE DETAIL VALIDATION AND HR VERIFY ASSISTANT
# Altos Technologies Technical Assignment
# ============================================================

# STEP 1: IMPORT LIBRARIES

import pandas as pd
import re
from datetime import datetime
from pathlib import Path


# STEP 2: FILE SETTINGS

DATA_FILE = Path("candidate_details.csv")
UPDATED_FILE = Path("updated_candidate_details.csv")
AUDIT_FILE = Path("candidate_audit_log.csv")
REPORT_FILE = Path("final_hr_interview_report.csv")
MASKED_REPORT_FILE = Path("masked_candidate_report.csv")

MAX_ATTEMPTS = 3

AUDIT_COLUMNS = [
    "timestamp",
    "candidate_id",
    "action",
    "field",
    "old_value",
    "new_value",
    "details"
]


# STEP 3: VALIDATE CANDIDATE NAME

def validate_name(name):

    if pd.isna(name) or not str(name).strip():
        return "Missing"

    value = str(name).strip()

    if len(value) < 2 or not re.search(r"[A-Za-z]", value):
        return "Invalid"

    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]*", value):
        return "Invalid"

    return "Valid"


# STEP 4: VALIDATE EMAIL

def validate_email(email):

    if pd.isna(email) or not str(email).strip():
        return "Missing"

    value = str(email).strip()

    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    if re.fullmatch(pattern, value):
        return "Valid"

    return "Invalid"


# STEP 5: VALIDATE PHONE NUMBER

def validate_phone(phone):

    if pd.isna(phone) or not str(phone).strip():
        return "Missing"

    value = str(phone).strip()

    if not value.isdigit():
        return "Invalid"

    if len(value) != 10 or value[0] not in "6789":
        return "Invalid"

    return "Valid"


# STEP 6: VALIDATE ADDRESS

def validate_address(address):

    if pd.isna(address) or not str(address).strip():
        return "Missing"

    value = str(address).strip()

    # Basic address completeness check
    if len(value) < 10 or "," not in value:
        return "Needs Confirmation"

    return "Valid"


# STEP 7: VALIDATION RULES

VALIDATORS = {
    "name": validate_name,
    "email": validate_email,
    "phone": validate_phone,
    "address": validate_address
}


# STEP 8: QUESTIONS FOR INVALID DETAILS

QUESTION_TEXT = {
    "name": "Please confirm your full name: ",
    "email": "Please provide your correct email address: ",
    "phone": "Please confirm your 10-digit mobile number: ",
    "address": "Please provide your complete address: "
}


# STEP 9: LOAD CANDIDATE DATA

def load_candidates():

    if DATA_FILE.exists():

        data = pd.read_csv(DATA_FILE)

        required = [
            "candidate_id",
            "name",
            "email",
            "phone",
            "address"
        ]

        missing = [
            col for col in required
            if col not in data.columns
        ]

        if missing:
            raise ValueError(
                "Missing columns: " + ", ".join(missing)
            )

        return data[required].copy()

    # Sample data used only if the original CSV is missing

    sample = [
        {
            "candidate_id": 101,
            "name": "Rahul Kumar",
            "email": "rahul@gmail.com",
            "phone": "9876543210",
            "address": "Kochi, Kerala"
        },
        {
            "candidate_id": 102,
            "name": "Anjali",
            "email": "anjali123",
            "phone": "98765432101",
            "address": ""
        },
        {
            "candidate_id": 103,
            "name": "Arun Nair",
            "email": "arun@gmail.com",
            "phone": "9876543211",
            "address": "Trivandrum, Kerala"
        },
        {
            "candidate_id": 104,
            "name": "",
            "email": "meera@gmail.com",
            "phone": "9876543212",
            "address": "Kollam, Kerala"
        }
    ]

    return pd.DataFrame(sample)


# STEP 10: CHECK DUPLICATE DETAILS

def duplicate_for_other_candidate(
    candidate_id, field, value, data
):

    value = str(value or "").strip()

    if not value:
        return False

    other_rows = data[
        data["candidate_id"] != candidate_id
    ]

    values = (
        other_rows[field]
        .astype("string")
        .fillna("")
        .str.strip()
    )

    if field == "email":
        return bool(
            (values.str.lower() == value.lower()).any()
        )

    return bool((values == value).any())


# STEP 11: REFRESH VALIDATION STATUSES

def refresh_statuses(data):

    data = data.copy()

    data["Name_Status"] = data["name"].apply(validate_name)
    data["Email_Status"] = data["email"].apply(validate_email)
    data["Phone_Status"] = data["phone"].apply(validate_phone)
    data["Address_Status"] = data["address"].apply(validate_address)

    email_norm = (
        data["email"].fillna("").astype(str).str.strip().str.lower()
    )

    phone_norm = (
        data["phone"].fillna("").astype(str).str.strip()
    )

    data["Email_Duplicate"] = (
        email_norm.ne("") &
        email_norm.duplicated(keep=False)
    )

    data["Phone_Duplicate"] = (
        phone_norm.ne("") &
        phone_norm.duplicated(keep=False)
    )

    return data


# STEP 12: GENERATE QUESTIONS ONLY FOR PROBLEMATIC DETAILS

def generate_questions(candidate, data):

    questions = {}

    for field, validator in VALIDATORS.items():

        status = validator(candidate.get(field, ""))

        if status != "Valid":
            questions[field] = QUESTION_TEXT[field]

    if duplicate_for_other_candidate(
        candidate.get("candidate_id"),
        "email",
        candidate.get("email", ""),
        data
    ):

        questions["email_duplicate"] = (
            "This email appears on another candidate record. "
            "Please confirm that it belongs to you; "
            "HR review will still be required: "
        )

    if duplicate_for_other_candidate(
        candidate.get("candidate_id"),
        "phone",
        candidate.get("phone", ""),
        data
    ):

        questions["phone_duplicate"] = (
            "This phone number appears on another candidate record. "
            "Please confirm that it belongs to you; "
            "HR review will still be required: "
        )

    return questions


# STEP 13: LOAD AUDIT LOG

def load_audit_log():

    if AUDIT_FILE.exists() and AUDIT_FILE.stat().st_size > 0:

        try:

            existing = pd.read_csv(AUDIT_FILE)

            for col in AUDIT_COLUMNS:

                if col not in existing.columns:
                    existing[col] = ""

            return existing[AUDIT_COLUMNS].copy()

        except pd.errors.EmptyDataError:

            print("Empty audit log. Creating a new audit log.")

    return pd.DataFrame(columns=AUDIT_COLUMNS)


# STEP 14: RECORD EVERY ACTION

def log_action(
    candidate_id,
    action,
    field="",
    old_value="",
    new_value="",
    details=""
):

    global audit_df

    record = {
        "timestamp": datetime.now().isoformat(
            timespec="seconds"
        ),
        "candidate_id": candidate_id,
        "action": action,
        "field": field,
        "old_value": old_value,
        "new_value": new_value,
        "details": details
    }

    audit_df = pd.concat(
        [audit_df, pd.DataFrame([record])],
        ignore_index=True
    )

    audit_df.to_csv(AUDIT_FILE, index=False)


# STEP 15: ASK AND VALIDATE ANSWERS

def ask_for_valid_answer(field):

    for attempt in range(1, MAX_ATTEMPTS + 1):

        answer = input(QUESTION_TEXT[field]).strip()

        status = VALIDATORS[field](answer)

        if status == "Valid":
            return answer, True

        print("That answer needs attention:", status)

        if attempt < MAX_ATTEMPTS:
            print("Please try again.")

    return "", False


# STEP 16: CHECK CANDIDATE READINESS

def candidate_readiness(row, data):

    issues = []

    for field, validator in VALIDATORS.items():

        status = validator(row.get(field, ""))

        if status != "Valid":
            issues.append(field + ": " + status)

    if duplicate_for_other_candidate(
        row["candidate_id"],
        "email",
        row["email"],
        data
    ):
        issues.append("Duplicate email - HR review required")

    if duplicate_for_other_candidate(
        row["candidate_id"],
        "phone",
        row["phone"],
        data
    ):
        issues.append("Duplicate phone - HR review required")

    if not issues:

        return "Ready for HR interview (basic checks passed)"

    return "Details need attention: " + "; ".join(issues)


# STEP 17: HR ACCESS CHECK

def check_hr_access(user_role):

    # Demonstration only.
    # Real systems require proper authentication and authorization.

    return str(user_role).strip().upper() == "HR"


# STEP 18: MASK EMAIL

def mask_email(email):

    value = str(email or "")

    if "@" not in value:
        return "Hidden"

    username, domain = value.split("@", 1)

    if username:
        return username[:1] + "***@" + domain

    return "Hidden"


# STEP 19: MASK PHONE NUMBER

def mask_phone(phone):

    value = str(phone or "")

    if len(value) == 10 and value.isdigit():

        return "******" + value[-4:]

    return "Hidden"


# STEP 20: BUILD HR INTERVIEW REPORT

def build_hr_report(data):

    rows = []

    for _, row in data.iterrows():

        rows.append({

            "Candidate_ID": row["candidate_id"],

            "Candidate_Name": row["name"] or "Unknown",

            "Email_Status": validate_email(row["email"]),

            "Phone_Status": validate_phone(row["phone"]),

            "Address_Status": validate_address(row["address"]),

            "HR_Status": candidate_readiness(row, data)

        })

    return pd.DataFrame(rows)


# STEP 21: MAIN HR VERIFY ASSISTANT

def hr_verify_assistant():

    global df

    print("\n===================================")
    print("       HR VERIFY ASSISTANT")
    print("===================================")

    print("I will help verify your candidate details.")

    raw_id = input(
        "Please enter your Candidate ID: "
    ).strip()

    if not raw_id.isdigit():

        print("Candidate ID must contain digits.")
        return

    candidate_id = int(raw_id)

    rows = df[
        df["candidate_id"] == candidate_id
    ]

    if rows.empty:

        print("Candidate not found. Please contact HR.")

        log_action(
            candidate_id,
            "Candidate lookup failed",
            details="No matching candidate ID"
        )

        return

    row_index = rows.index[0]

    original = df.loc[row_index].copy()

    candidate = original.to_dict()

    print("\nCandidate record found.")

    print(
        "Hello,",
        candidate["name"] if candidate["name"] else "Candidate"
    )

    proposed = {}
    unresolved = []

    questions = generate_questions(candidate, df)

    if not questions:

        print("Your basic details have passed the checks.")

    else:

        print("\nLet's check only the details that need attention.")

    # Ask only about invalid or missing fields

    for field in ["name", "email", "phone", "address"]:

        if field not in questions:
            continue

        answer, valid = ask_for_valid_answer(field)

        if valid:

            proposed[field] = answer

        else:

            unresolved.append(field)

            log_action(
                candidate_id,
                "Validation failed",
                field=field,
                old_value=candidate.get(field, ""),
                details="Maximum attempts reached; original value retained"
            )

    # Check duplicate details

    duplicate_flags = []

    for field, duplicate_key in [
        ("email", "email_duplicate"),
        ("phone", "phone_duplicate")
    ]:

        if duplicate_key in questions:

            confirmation = input(
                questions[duplicate_key]
            ).strip().upper()

            log_action(
                candidate_id,
                "Duplicate detail confirmation",
                field=field,
                old_value=candidate.get(field, ""),
                new_value=confirmation,
                details="Duplicate remains subject to HR review"
            )

            duplicate_flags.append(field)

    if unresolved:

        print(
            "\nSome details could not be validated. "
            "No changes were saved for those fields."
        )

    if not proposed:

        print("There are no validated corrections to save.")

    else:

        print("\nPROPOSED CHANGES")
        print("----------------")

        for field, new_value in proposed.items():

            print(field.title() + ":")

            print("  Old:", original[field])

            print("  New:", new_value)

        approval = input(
            "\nDoes the candidate approve these changes? "
            "Type YES to confirm: "
        ).strip().upper()

        if approval == "YES":

            for field, new_value in proposed.items():

                old_value = str(original[field])

                if old_value != new_value:

                    df[field] = df[field].astype("object")

                    df.loc[row_index, field] = str(new_value)

                    log_action(
                        candidate_id,
                        "Candidate-approved correction",
                        field=field,
                        old_value=old_value,
                        new_value=new_value,
                        details="Updated only after candidate confirmation"
                    )

            print("Candidate-approved corrections saved.")

        else:

            log_action(
                candidate_id,
                "Update not approved",
                details="Candidate did not confirm; original details retained"
            )

            print("No changes were saved.")

    # Refresh and save the records

    df = refresh_statuses(df)

    df.to_csv(UPDATED_FILE, index=False)

    audit_df.to_csv(AUDIT_FILE, index=False)

    final_row = df[
        df["candidate_id"] == candidate_id
    ].iloc[0]

    final_status = candidate_readiness(final_row, df)

    print("\nFINAL RESULT")
    print("------------")

    print("Candidate ID:", candidate_id)

    print("HR status:", final_status)

    if duplicate_flags:

        print(
            "Duplicate fields require HR review:",
            ", ".join(duplicate_flags)
        )

    print("Updated candidate data and audit log have been saved.")


# STEP 22: CREATE REPORTS

def create_reports():

    global df

    df = refresh_statuses(df)

    df.to_csv(UPDATED_FILE, index=False)

    report = build_hr_report(df)

    report.to_csv(REPORT_FILE, index=False)

    audit_df.to_csv(AUDIT_FILE, index=False)

    masked = df[
        ["candidate_id", "name", "email", "phone"]
    ].copy()

    masked["email"] = masked["email"].apply(mask_email)

    masked["phone"] = masked["phone"].apply(mask_phone)

    masked.to_csv(MASKED_REPORT_FILE, index=False)

    print("\nReports saved:")

    print("-", UPDATED_FILE)

    print("-", REPORT_FILE)

    print("-", AUDIT_FILE)

    print("-", MASKED_REPORT_FILE)

    return report


# STEP 23: AUTOMATED VALIDATION TESTS

def run_validation_tests():

    tests = [

        ("Valid name", validate_name("Meera Nair"), "Valid"),

        ("Missing name", validate_name(""), "Missing"),

        ("Valid email", validate_email("meera@gmail.com"), "Valid"),

        ("Invalid email", validate_email("meera123"), "Invalid"),

        ("Valid phone", validate_phone("9876543210"), "Valid"),

        ("Invalid phone", validate_phone("98765432101"), "Invalid"),

        ("Missing address", validate_address(""), "Missing")

    ]

    results = []

    for test_name, actual, expected in tests:

        results.append({

            "Test": test_name,

            "Expected": expected,

            "Actual": actual,

            "Result": "PASS" if actual == expected else "FAIL"

        })

    result_df = pd.DataFrame(results)

    print(result_df.to_string(index=False))

    print(
        "\nPassed:",
        int((result_df["Result"] == "PASS").sum()),
        "of",
        len(result_df)
    )

    return result_df


# STEP 24: LOAD PROJECT DATA

if UPDATED_FILE.exists():

    df = pd.read_csv(UPDATED_FILE)

    print("Loading previously updated candidate records.")

else:

    df = load_candidates()

    print("Loading original candidate records.")


df["candidate_id"] = pd.to_numeric(
    df["candidate_id"],
    errors="coerce"
)

for column in ["name", "email", "phone", "address"]:

    df[column] = df[column].fillna("").astype(str)


df = refresh_statuses(df)

audit_df = load_audit_log()


# STEP 25: PROJECT READY

print("\n===================================")
print("HR CANDIDATE VALIDATION PROJECT")
print("===================================")

print("Project loaded successfully.")

print("Total candidates:", len(df))

print("\nAvailable functions:")

print("1. hr_verify_assistant()")
print("2. run_validation_tests()")
print("3. create_reports()")

print("\nReady to start!")


hr_verify_assistant()

run_validation_tests()

create_reports()

check_hr_access("HR")


# STEP 26: CREATE FINAL PROJECT ZIP FILE

import zipfile
from pathlib import Path

# Files to include in the ZIP
files_to_zip = [
    "HR_Candidate_Detail_Validation_Final.py",
    "HR_Candidate_Detail_Validation.ipynb",
    "README.md",
    "candidate_details.csv",
    "updated_candidate_details.csv",
    "candidate_audit_log.csv",
    "final_hr_interview_report.csv",
    "masked_candidate_report.csv"
]

# ZIP filename
zip_name = "HR_Candidate_Validation_Final.zip"

# Check whether all files exist
for filename in files_to_zip:
    if not Path(filename).exists():
        raise FileNotFoundError(
            "File not found: " + filename
        )

# Create ZIP file
with zipfile.ZipFile(
    zip_name,
    "w",
    compression=zipfile.ZIP_DEFLATED
) as zip_file:

    for filename in files_to_zip:
        zip_file.write(
            filename,
            arcname=filename
        )

# Verify ZIP file
with zipfile.ZipFile(zip_name, "r") as zip_file:

    print("ZIP CONTENTS:")

    for filename in zip_file.namelist():
        print("PASS -", filename)

    error = zip_file.testzip()

    if error is None:
        print("\nZIP integrity: SUCCESS")
    else:
        print("\nZIP integrity error:", error)

print("\nFINAL ZIP CREATED SUCCESSFULLY")
print("Filename:", zip_name)


from pathlib import Path

print("CURRENT FOLDER:")
print(Path.cwd())

print("\nFILES AVAILABLE:")
for file in Path.cwd().iterdir():
    print(file.name)

from pathlib import Path

folder = Path("HR_Candidate_Validation_Finale")

print("Exists:", folder.exists())
print("Is folder:", folder.is_dir())

if folder.is_dir():
    print("\nFiles inside:")
    for item in folder.iterdir():
        print(item.name)

