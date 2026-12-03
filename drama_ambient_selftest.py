"""20s silent selftest for the BT-55 ambient layer (no TTS). Lake, warung, kos at night."""
SERIES = "Bayu Vlog"
TITLE = "Ambient selftest"
PART = 0
EPID = "ambient-selftest"
EPISODE = [
    dict(kind="title", bg="danau_diamond", dur=1.5),
    dict(bg="danau_diamond", actors={
        "bayu": dict(x=520),
        "udin": dict(x=900),
    }, beats=[
        ("cam", "wide"),
        ("wait", 6.0),
    ]),
    dict(bg="warung", actors={
        "ningsih": dict(x=700),
        "bayu": dict(x=1150),
    }, beats=[
        ("cam", "wide"),
        ("wait", 6.0),
    ]),
    dict(bg="kos_teras", grade="night", actors={
        "rara": dict(x=800),
    }, beats=[
        ("cam", "wide"),
        ("wait", 6.5),
    ]),
]
