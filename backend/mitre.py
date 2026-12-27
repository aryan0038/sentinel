"""ATT&CK technique names for the IDs present in the dataset (names as published by MITRE)."""
NAMES = {
    "T1580": "Cloud Infrastructure Discovery", "T1526": "Cloud Service Discovery",
    "T1530": "Data from Cloud Storage", "T1098": "Account Manipulation", "T1078": "Valid Accounts",
    "T1552": "Unsecured Credentials", "T1110.003": "Brute Force: Password Spraying",
    "T1562.008": "Impair Defenses: Disable or Modify Cloud Logs",
    "T1621": "Multi-Factor Authentication Request Generation",
    "T1555.006": "Credentials from Password Stores: Cloud Secrets Management Stores",
    "T1578.005": "Modify Cloud Compute Infrastructure: Modify Cloud Compute Configurations",
    "T1021.008": "Remote Services: Direct Cloud VM Connections", "T1537": "Transfer Data to Cloud Account",
    "T1562.007": "Impair Defenses: Disable or Modify Cloud Firewall",
    "T1087.004": "Account Discovery: Cloud Account", "T1485": "Data Destruction",
    "T1486": "Data Encrypted for Impact", "T1586.003": "Compromise Accounts: Cloud Accounts",
    "T1201": "Password Policy Discovery", "T1110.001": "Brute Force: Password Guessing",
    "T1119": "Automated Collection", "T1204.003": "User Execution: Malicious Image",
    "T1204": "User Execution", "T1098.003": "Account Manipulation: Additional Cloud Roles",
    "T1110.002": "Brute Force: Password Cracking", "T1078.004": "Valid Accounts: Cloud Accounts",
    "T1185": "Browser Session Hijacking", "T1490": "Inhibit System Recovery",
    "T1556.006": "Modify Authentication Process: Multi-Factor Authentication",
}
SPECIAL = {"SPIKE-INSTANCES": "Instance-launch spike (no ATT&CK ID)",
           "STRATUS": "Stratus Red Team simulations (various techniques)"}


def describe(tid: str) -> dict:
    if tid in NAMES:
        url = "https://attack.mitre.org/techniques/" + tid.replace(".", "/") + "/"
        return {"id": tid, "name": NAMES[tid], "url": url}
    return {"id": tid, "name": SPECIAL.get(tid, ""), "url": None}
