ROLE_LEVELS = {
    "SUPERADMIN": None,
    "CITY_ADMIN": "CITY",
    "CITY_VALIDATOR": "CITY",
    "DISTRICT_VALIDATOR": "DISTRICT",
    "VILLAGE_VALIDATOR": "VILLAGE",
    "RW_VALIDATOR": "RW",
    "RT_OPERATOR": "RT",
    "OPD_VIEWER": "ANY",
    "LEADER_VIEWER": "ANY",
}
ROLE_NAMES = {
    "SUPERADMIN": "Administrator sistem",
    "CITY_ADMIN": "Administrator kota",
    "CITY_VALIDATOR": "Validator BAPPERIDA",
    "DISTRICT_VALIDATOR": "Validator kecamatan",
    "VILLAGE_VALIDATOR": "Validator kelurahan",
    "RW_VALIDATOR": "Validator RW",
    "RT_OPERATOR": "Operator RT",
    "OPD_VIEWER": "Pembaca OPD",
    "LEADER_VIEWER": "Pimpinan",
}
ROLE_PERMISSIONS = {
    "SUPERADMIN": {"users.manage", "regions.read", "regions.manage", "audit.read"},
    "CITY_ADMIN": {"regions.read", "regions.manage", "instruments.manage"},
    "CITY_VALIDATOR": {"regions.read", "submission.approve.city"},
    "DISTRICT_VALIDATOR": {"regions.read", "submission.approve.district"},
    "VILLAGE_VALIDATOR": {"regions.read", "submission.approve.village"},
    "RW_VALIDATOR": {"regions.read", "submission.approve.rw"},
    "RT_OPERATOR": {"regions.read", "submission.edit"},
    "LEADER_VIEWER": {"regions.read"},
    "OPD_VIEWER": set(),  # Sectoral data access is not active before its approved phase.
}
