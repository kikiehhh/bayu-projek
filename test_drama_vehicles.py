"""BT-56: vehicle library tests (registry, physics/seat checks, acts hooks, interiors, geometry)."""
import json
import math
from pathlib import Path

import unittest

import drama_acts as ACT
import drama_producer as PR
import drama_satpam as SP
import drama_vehicles as V
import drama_vehicles_art as A


def test_registry_complete():
    kinds = {v["kind"] for v in V.VEHICLES.values()}
    assert kinds == {"sepeda", "motor", "mobil", "kereta", "pesawat"}
    fams = {v["family"] for v in V.VEHICLES.values()}
    assert {"ontel", "biasa", "bebek", "matic", "ojol", "sport", "mpv", "sedan", "pickup", "angkot", "kereta", "pesawat"} <= fams
    assert len([v for v in V.VEHICLES if v.startswith("ontel")]) >= 2
    assert len([v for v in V.VEHICLES if v.startswith("biasa")]) >= 2


def test_wheels_rest_on_ground():
    for vid in V.VEHICLES:
        if V.VEHICLES[vid]["kind"] in ("sepeda", "motor", "mobil"):
            fam = V.VEHICLES[vid]["family"]
            r = V.wheel_radius(vid)
            # wheel centre sits at -r in every drawing (y up negative) -> lowest point = 0
            src = {"ontel": A.BIKE_GEOM, "biasa": A.BIKE_GEOM, "bebek": A.MOTOR_GEOM, "matic": A.MOTOR_GEOM, "ojol": A.MOTOR_GEOM,
                   "sport": A.MOTOR_GEOM, "mpv": A.CAR_GEOM, "sedan": A.CAR_GEOM, "pickup": A.CAR_GEOM, "angkot": A.CAR_GEOM}[fam]
            assert src[fam]["r"] == r


def test_rolling_without_slipping():
    # one wheel circumference of travel = exactly 360 degrees
    for vid in ("ontel_hitam", "matic_putih", "sedan_biru"):
        circ = 2 * math.pi * V.wheel_radius(vid)
        assert abs(V.wheel_angle_for(vid, circ) - 360.0) < 1e-3


GEO_CASES = [
    ("ontel_hitam", {"pengendara": "bayu", "boncengan": "udin"}), ("biasa_merah", {"pengendara": "kevin"}),
    ("bebek_merah", {"pengemudi": "bayu"}), ("matic_putih", {"pengemudi": "dewi", "boncengan": "tari"}),
    ("sport_biru", {"pengemudi": "bayu"}), ("sedan_biru", {"driver": "udin", "front": "ratna", "rear": "bayu"}),
    ("pickup_hijau", {"driver": "harjo", "front": "ningsih"}), ("angkot_hijau", {"driver": "ujang", "mid": "ningsih", "rear": "tole"}),
]


def test_geometry_hips_on_seats():
    for vid, riders in GEO_CASES:
        rep = V.geometry_report(vid, riders)
        assert rep["ok"], rep
        assert all(e < 1.0 for e in rep["hip_err_cm"].values())


def test_pedal_reach():
    rep = V.geometry_report("biasa_merah", {"pengendara": "bayu"})
    assert rep["leg_reach_cm"] <= 86 * 1.0 + 6


def test_every_vehicle_draws():
    for vid in V.VEHICLES:
        back, front, org = V._draw(vid, 33.0, 0.6 if V.VEHICLES[vid]["kind"] in ("kereta", "pesawat") else 1.0)
        assert back.size == front.size and back.getbbox() or front.getbbox()


def test_rider_physics_rules():
    ok = {"set": "jalan", "cast": ["bayu", "udin"], "ride": {"vehicle": "bebek_merah", "riders": {"pengemudi": "bayu", "boncengan": "udin"}}}
    assert SP.check_vehicles({"scenes": [ok]}) == []
    water = dict(ok, set="danau_diamond")
    assert any("water" in p for p in SP.check_vehicles({"scenes": [water]}))
    no_driver = {"set": "jalan", "cast": ["bayu"], "ride": {"vehicle": "sedan_biru", "riders": {"rear": "bayu"}}}
    assert any("driver" in p for p in SP.check_vehicles({"scenes": [no_driver]}))
    dup = {"set": "jalan", "cast": ["bayu", "udin"], "ride": {"vehicle": "matic_putih", "riders": {"pengemudi": "bayu", "boncengan": "udin", "tas": "x"}}}
    assert any("does not exist" in p for p in SP.check_vehicles({"scenes": [dup]}))
    box = {"set": "jalan", "cast": ["joko", "udin"], "ride": {"vehicle": "matic_ojol", "riders": {"pengemudi": "joko", "boncengan": "udin"}}}
    assert any("box" in p for p in SP.check_vehicles({"scenes": [box]}))
    crowd = {"set": "kereta_krl_dalam", "cast": ["a", "b", "c", "d", "e", "f", "g"], "lines": []}
    assert any("seats" in p for p in SP.check_vehicles({"scenes": [crowd]}))


def test_acts_keywords_and_negation():
    assert ACT.detect("Bayu naik motor ke pasar") == "naik_motor"
    assert ACT.detect("dia lagi gowes di jalan") == "naik_sepeda"
    assert ACT.detect("naik kereta pagi") == "naik_kereta"
    assert ACT.detect("duduk di pesawat sambil lihat awan") == "di_pesawat"
    assert ACT.detect("tidak naik kereta") is None
    assert ACT.detect("nyetir mobil") == "nyetir"            # existing acts keep working
    assert ACT.detect("lagi mancing") == "mancing"
    assert "naik_motor" in ACT.ACTS


def test_producer_review_and_autofix():
    ep = {"scenes": [{"set": "jalan", "cast": ["bayu", "udin"], "action": "Bayu naik motor", "lines": []},
                     {"set": "jalan", "cast": ["bayu"], "action": "Bayu naik pesawat ke Bali", "lines": []}]}
    arep = PR.review_actions(ep)
    assert {r["act"] for r in arep["missing"]} == {"naik_motor", "di_pesawat"}
    PR.fix_actions(ep, arep)
    assert ep["scenes"][0]["ride"]["riders"]["pengemudi"] == "bayu"
    assert ep["scenes"][0]["ride"]["riders"].get("boncengan") == "udin"
    assert ep["scenes"][1]["set"] == "pesawat_kabin"
    assert PR.review_actions(ep)["missing"] == []
    assert SP.check_vehicles(ep) == []


def test_interiors_registered_as_cabins_and_sets():
    import drama_sets_places2 as P2
    from drama_sets import SETS
    for sid in ("mobil_sedan_depan", "mobil_pickup_depan", "kereta_krl_dalam", "kereta_eksekutif_dalam", "pesawat_kabin"):
        assert sid in SETS and sid in P2.CABINS
        cab = P2.CABINS[sid]
        assert cab["windows"] and cab["seats"].get("driver") and cab["seated_y"] >= 1000
    for sid in ("kereta_lorong", "pesawat_kabin_lorong"):
        assert sid in SETS and sid not in P2.CABINS      # standing sets
    # the producer's existing seat convention still works with them
    assert P2.CABINS["pesawat_kabin"]["seats"]["front"] > P2.CABINS["pesawat_kabin"]["seats"]["driver"]


def test_interior_frames_render():
    for sid, cast in (("mobil_sedan_depan", ["bayu", "udin"]), ("kereta_krl_dalam", ["bayu", "udin", "dewi"]), ("pesawat_kabin", ["bayu"])):
        for night in (False, True):
            im = V.interior_frame(sid, cast, 0.4, night=night, scale=0.25)
            assert im.size == (480, 270)


def test_compose_ride_frame_has_riders_above_wheels():
    fr, info = V.ride_frame("matic_putih", {"pengemudi": "bayu"}, 0.5, size=(960, 540), ppc=1.5)
    assert fr.size == (960, 540)
    hip = info["riders"]["pengemudi"]["hip"]
    assert hip[1] < info["ground_y"] - 60        # hips well above the ground line (not floating below / not under the road)


def test_manifest_matches_registry():
    p = Path(__file__).resolve().parent / "drama_assets" / "vehicles" / "manifest.json"
    if not p.is_file():
        return
    man = json.loads(p.read_text())
    assert set(man["vehicles"]) == set(V.VEHICLES)
    for vid, ent in man["vehicles"].items():
        assert (p.parent / ent["files"]["side"]).is_file()


class VehicleTests(unittest.TestCase):
    pass


for _n, _f in list(globals().items()):
    if _n.startswith("test_") and callable(_f):
        setattr(VehicleTests, _n, (lambda f: lambda self: f())(_f))


if __name__ == "__main__":
    unittest.main()


class SteeringWheelGone(unittest.TestCase):
    def test_no_wheel_graphics(self):
        import drama_rig as R
        self.assertFalse(R.SHOW_STEERING_WHEEL)
        import inspect
        import drama_cabins as CB
        import drama_sets_places2 as P2
        self.assertNotIn("steering wheel (rim", inspect.getsource(P2.draw_mpv_front_fg))
        self.assertNotIn("a0 + steer", inspect.getsource(CB.draw_fg))

    def test_driver_arms_forward_in_front_cabins(self):
        import drama_acts as ACT
        for bg in ("mobil_depan", "mobil_sedan_depan", "mobil_pickup_depan"):
            st = ACT.apply({"pose": "sit"}, "nyetir", 1.0, 1.0, 1.0, "bayu", bg=bg)
            self.assertEqual(st["pose"], "sit")
            (rx, ry), (lx, ly) = st["hands"]
            self.assertLess(abs(rx - lx), 25)          # both hands together in front of the chest
