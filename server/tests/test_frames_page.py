"""The Frames card (W-833 step 3): one row component for every screen.

A frame is a frame — the kit on the wall, a second kit, a TRMNL, a tablet —
so the page renders the SAME row for all of them and offers each only what its
own capabilities allow. Nothing shared is offered per frame, and no frame
setting is rendered anywhere but that row.
"""
from __future__ import annotations

import re

from html import escape
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from featherframe.render import pipeline
from tests._frames import EE02_PANEL, EE03_PANEL

GRAY = {"X-Device-Id": "AA:AA:AA:00:00:03", "X-Panel": EE03_PANEL,
        "X-Board": "XIAO ESP32-S3 Plus + EE03", "X-Battery-Voltage": "3.95",
        "X-Battery-Percent": "72", "X-Wifi-Rssi": "-61", "X-FF-Version": "2026.09.20"}
COLOUR = {"X-Device-Id": "BB:BB:BB:00:00:02", "X-Panel": EE02_PANEL,
          "X-Board": "XIAO ESP32-S3 Plus + EE02"}
TRMNL_X = {"ID": "CC:CC:CC:00:00:01", "Model": "x", "Width": "1872", "Height": "1404",
           "Battery-Voltage": "4.02"}
KOBO = {"ID": "DD:DD:DD:00:00:01"}          # a script client: an ID and nothing else
PAGE = "/api/view/state?viewer=PAGE-TEST&w=1536&h=2048&device=iPad"

ROW_END = "\n    </li>"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FEATHERFRAME_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("FEATHERFRAME_PLATES_DIR", str(tmp_path / "plates"))
    from featherframe.app import app
    from featherframe.service import FeatherframeService
    pipeline.DITHER_OVERRIDE = "none"
    svc = FeatherframeService()
    svc.source.db_path = str(tmp_path / "missing.db")
    svc._render_welcome(svc._clock(), False)
    app.state.service = svc
    return TestClient(app)


def _populate(client):
    """One of each kind of screen, all asked for and all added — every frame of
    every transport is approved on the server (W-833)."""
    svc = client.app.state.service
    client.get("/api/frame", headers=GRAY)
    client.get("/api/frame", headers=COLOUR)
    client.get("/api/display", headers=TRMNL_X)
    client.get("/api/display", headers=KOBO)
    client.get(PAGE)
    for fid in (GRAY["X-Device-Id"], COLOUR["X-Device-Id"], TRMNL_X["ID"], KOBO["ID"],
                "PAGE-TEST"):
        assert client.post("/api/frames", data={"id": fid, "action": "add"}).status_code == 200
    client.get("/api/frame", headers=GRAY)                    # its telemetry, now it is on
    svc.tick()
    return svc


def _card(client) -> str:
    return client.get("/").text.split('id="frames-card"')[1].split("</section>")[0]


def _row(card: str, frame_id: str) -> str:
    return card.split(f'data-frame="{frame_id}"')[1].split(ROW_END)[0]


def _listed(svc, frame_id: str) -> dict:
    """A frame as the page gets it, its summary read with plain spaces (the
    schedule in it is held together with no-break spaces)."""
    fr = [f for f in svc.frames_list() if f["id"] == frame_id][0]
    return {**fr, "summary": fr["summary"].replace("\u00a0", " ")}


# -- one row component, controls by capability --------------------------------
# What each kind of screen has, and what it must NOT be offered.
WANTED = {
    "gray kit": (GRAY["X-Device-Id"],
                 ["name", "shows", "rotation", "power_mode",
                  "wake_interval_minutes", "mat_inset_pct", "mat_offset_x_px",
                  "mat_offset_y_px"],
                 ["fmt", "dark_quiet", "width", "height", "device_poll_seconds"]),
    "colour kit": (COLOUR["X-Device-Id"],
                   ["name", "shows", "rotation", "power_mode", "mat_inset_pct"],
                   ["fmt", "dark_quiet", "width", "height"]),
    "sized TRMNL": (TRMNL_X["ID"],
                    ["name", "shows", "rotation"],
                    ["power_mode", "mat_inset_pct", "fmt", "dark_quiet",
                     "width", "height"]),
    "unsized TRMNL": (KOBO["ID"],
                      ["name", "shows", "rotation", "width", "height"],
                      ["power_mode", "mat_inset_pct", "fmt", "dark_quiet"]),
    "page": ("PAGE-TEST",
             ["name", "shows"],
             ["rotation", "power_mode", "mat_inset_pct", "width", "height",
              "fmt", "dark_quiet"]),
}


@pytest.mark.parametrize("kind", sorted(WANTED))
def test_each_screen_gets_the_same_row_with_only_its_own_controls(client, kind):
    _populate(client)
    frame_id, has, has_not = WANTED[kind]
    row = _row(_card(client), frame_id)
    # The same component every time, and it IS the page's disclosure: a
    # details.disc whose summary carries the frame's health, then its
    # settings, its Details, then Save and Remove.
    for part in ('<summary>', 'class="fr-main"', 'class="fr-desc"',
                 'class="fr-body"', '<span>Details</span>',
                 'data-fr-action="save"', 'data-fr-action="forget"'):
        assert part in row, part
    for field in has:
        assert f'data-f="{field}"' in row, field
    for field in has_not:
        assert f'data-f="{field}"' not in row, field


def _select(row: str, field: str) -> str:
    return row.split(f'data-f="{field}"')[1].split("</select>")[0]


def test_the_collapsed_row_says_the_schedule_that_frame_follows(client):
    """Quiet hours only switch a frame on individual detections to the
    collage; the interval only redraws a frame on the collage. Each row says
    its own, and nothing of the other's (W-906)."""
    svc = _populate(client)
    gray, colour = GRAY["X-Device-Id"], COLOUR["X-Device-Id"]
    assert svc.config.quiet_hours_mode == "sun" and svc.config.collage_interval_hours == 6
    assert _listed(svc, gray)["summary"] == "EE03 · Individual detections · Collage Sunset → Sunrise"
    assert _listed(svc, colour)["summary"].endswith(" · Collage · Every 6 hours")
    assert "Sunset" not in _listed(svc, colour)["summary"]
    client.post("/settings", data={"section": "collage", "quiet_hours_mode": "custom",
                                   "quiet_hours_start": "22:00", "quiet_hours_end": "06:30"})
    client.post("/settings", data={"section": "collage", "collage_interval_hours": "12"})
    assert _listed(svc, gray)["summary"].endswith(" · Collage 10:00 PM → 6:30 AM")
    assert _listed(svc, colour)["summary"].endswith(" · Collage · Every 12 hours")
    # A frame changed to the other picture is told the other schedule at once.
    out = client.post(f"/api/frames/{gray}", json={"shows": "collage"}).json()
    mine = [f for f in out["frames"] if f["id"] == gray][0]
    assert mine["summary"] == "EE03 · Collage · Every\u00a012\u00a0hours"
    client.post("/settings", data={"section": "collage", "quiet_hours_mode": "off"})
    client.post(f"/api/frames/{gray}", json={"shows": "plates"})
    assert _listed(svc, gray)["summary"] == "EE03 · Individual detections"


def test_a_kits_rotation_is_only_the_ones_its_panel_takes(client):
    _populate(client)
    card = _card(client)
    gray = _select(_row(card, GRAY["X-Device-Id"]), "rotation")
    colour = _select(_row(card, COLOUR["X-Device-Id"]), "rotation")
    assert 'value="90"' in gray and 'value="270"' in gray and 'value="0"' not in gray
    assert 'value="0"' in colour and 'value="180"' in colour and 'value="90"' not in colour
    # A viewer turns in the render, so any quarter turn is drawable — in
    # degrees, like every other screen's.
    trmnl = _select(_row(card, TRMNL_X["ID"]), "rotation")
    for r in (0, 90, 180, 270):
        assert f'value="{r}"' in trmnl and ">%d\u00b0<" % r in trmnl


def test_the_collapsed_row_says_what_it_is_and_what_it_shows(client):
    svc = _populate(client)
    svc.config.quiet_hours_mode = "off"
    assert _listed(svc, GRAY["X-Device-Id"])["summary"].endswith(" · Individual detections")
    assert _listed(svc, COLOUR["X-Device-Id"])["summary"].endswith(" · Collage · Every 6 hours")
    # Unnamed, the title is the short of what it is and the summary the rest:
    # the collapsed row never says the same thing twice.
    gray = _listed(svc, GRAY["X-Device-Id"])
    assert gray["title"] == '10.3" Grayscale Frame' and gray["summary"] == "EE03 · Individual detections"
    page = _listed(svc, "PAGE-TEST")
    assert page["title"] == "iPad" and page["summary"] == "Individual detections"
    # Named, the summary says what it is in full.
    client.post("/api/frames/PAGE-TEST", json={"name": "Kitchen"})
    assert _listed(svc, "PAGE-TEST")["summary"] == "iPad · Individual detections"
    client.post("/api/frames/PAGE-TEST", json={"name": ""})
    card = _card(client)
    for fid in (GRAY["X-Device-Id"], "PAGE-TEST"):
        shown = _row(card, fid).split('class="fr-desc"')[1].split(">", 1)[1].split("<")[0]
        assert shown.replace("\u00a0", " ") == escape(_listed(svc, fid)["summary"], quote=False).replace(chr(34), "&#34;")


# -- no frame setting anywhere but the Frames card ----------------------------
FRAME_FIELDS = ("mode", "power_mode", "panel_rotation", "mat_inset_pct",
                "mat_offset_x_px", "mat_offset_y_px", "wake_interval_minutes",
                "device_poll_seconds", "panel")


def test_the_household_form_has_no_frame_fields(client):
    _populate(client)
    html = client.get("/").text
    # One form per section (W-878); together they are the household's.
    form = "".join(f.split("</form>")[0] for f in html.split('action="/settings"')[1:])
    for field in FRAME_FIELDS:
        assert f'name="{field}"' not in form, field
    # What is left is the household's, and it is still there.
    for field in ("quiet_hours_mode", "collage_interval_hours", "species_blocklist",
                  "detection_backend", "imagegen_enabled"):
        assert f'name="{field}"' in form, field


def test_settings_no_longer_accepts_frame_fields(client):
    svc = _populate(client)
    fid = GRAY["X-Device-Id"]
    before = svc.frame_config(svc.frames.get(fid))
    r = client.post("/settings", data={"quiet_hours_mode": "off", "panel_rotation": "270",
                                       "mat_inset_pct": "9.5", "power_mode": "sleep",
                                       "wake_interval_minutes": "60", "mode": "collage",
                                       "panel": "ee02"},
                    follow_redirects=False)
    assert r.status_code == 303
    after = svc.frame_config(svc.frames.get(fid))
    assert (after.panel_rotation, after.mat_inset_pct, after.power_mode,
            after.wake_interval_minutes, after.panel) == \
           (before.panel_rotation, before.mat_inset_pct, before.power_mode,
            before.wake_interval_minutes, before.panel)
    assert svc.frames.get(fid)["set"] == {}
    assert svc.config.quiet_hours_mode == "off"      # the household's did save


# -- saving one frame ---------------------------------------------------------
@pytest.mark.parametrize("frame_id", [GRAY["X-Device-Id"], COLOUR["X-Device-Id"],
                                      TRMNL_X["ID"], KOBO["ID"], "PAGE-TEST"])
def test_every_frame_can_be_renamed_through_the_one_endpoint(client, frame_id):
    svc = _populate(client)
    assert client.post(f"/api/frames/{frame_id}", json={"name": "Landing"}).json()["ok"]
    assert _listed(svc, frame_id)["title"] == "Landing"
    assert "Landing" in _row(_card(client), frame_id)
    # Blank falls back to what it is.
    assert client.post(f"/api/frames/{frame_id}", json={"name": "  "}).json()["ok"]
    row = _listed(svc, frame_id)
    assert row["name"] == "" and row["title"] == row["default_title"]


def test_a_save_takes_only_what_the_screen_has(client):
    """Capability validation: a page cannot be given a panel rotation, a mat or
    a power model, and no screen has a Look or a Dark in quiet hours any more."""
    svc = _populate(client)
    r = client.post("/api/frames/PAGE-TEST",
                    json={"shows": "collage", "fmt": "gray256", "dark_quiet": False,
                          "rotation": 90, "power_mode": "sleep", "mat_inset_pct": 9,
                          "nonsense": 1})
    assert r.json()["ok"]
    own = svc.frames.get("PAGE-TEST")["set"]
    assert own["shows"] == "collage"
    for refused in ("fmt", "dark_quiet", "rotation", "power_mode", "mat_inset_pct",
                    "nonsense"):
        assert refused not in own
    fid = GRAY["X-Device-Id"]
    assert client.post(f"/api/frames/{fid}", json={"fmt": "color", "dark_quiet": True,
                                                   "rotation": 270}).json()["ok"]
    own = svc.frames.get(fid)["set"]
    assert own["panel_rotation"] == 270 and "fmt" not in own and "dark_quiet" not in own


def test_a_sized_trmnl_is_not_asked_how_big_it_is(client):
    svc = _populate(client)
    assert client.post(f"/api/frames/{TRMNL_X['ID']}", json={"width": 800}).json()["ok"]
    assert "width" not in svc.frames.get(TRMNL_X["ID"])["set"]
    # The one that said nothing is asked, and keeps the answer.
    assert client.post(f"/api/frames/{KOBO['ID']}",
                       json={"width": 1264, "height": 1680}).json()["ok"]
    assert _listed(svc, KOBO["ID"])["settings"]["width"] == 1264


def test_a_frame_nobody_has_heard_of_is_a_404(client):
    _populate(client)
    assert client.post("/api/frames/ZZ:ZZ", json={"name": "Nowhere"}).status_code == 404
    assert client.post("/api/frames/ZZ:ZZ", json={"forget": True}).status_code == 404


def test_remove_forgets_any_frame(client):
    svc = _populate(client)
    assert client.post("/api/frames/PAGE-TEST", json={"forget": True}).json()["ok"]
    assert svc.frames.get("PAGE-TEST") is None
    assert 'data-frame="PAGE-TEST"' not in _card(client)


# -- asking, ignored, and the empty state -------------------------------------
def test_a_frame_that_is_asking_is_offered_add_or_ignore(client):
    client.get("/api/frame", headers=GRAY)
    client.get("/api/frame", headers=COLOUR)
    card = _card(client)
    assert "wants to connect" in card
    assert f'data-frame-action="add" data-frame-id="{COLOUR["X-Device-Id"]}"' in card
    assert f'data-frame-action="ignore" data-frame-id="{COLOUR["X-Device-Id"]}"' in card
    # There is no current frame, so there is nothing to replace.
    assert "Replace the current frame" not in card
    assert 'data-frame-action="switch"' not in card


def test_an_ignored_frame_folds_at_the_bottom_with_add_and_forget(client):
    client.get("/api/frame", headers=GRAY)
    client.get("/api/frame", headers=COLOUR)
    client.post("/api/frames", data={"id": GRAY["X-Device-Id"], "action": "add"})
    client.post("/api/frames", data={"id": COLOUR["X-Device-Id"], "action": "ignore"})
    card = _card(client)
    assert "Ignored (1)" in card and "wants to connect" not in card
    ignored = card.split('class="ign-list"')[1]
    assert f'data-frame-action="add" data-frame-id="{COLOUR["X-Device-Id"]}"' in ignored
    assert f'data-frame-action="forget" data-frame-id="{COLOUR["X-Device-Id"]}"' in ignored


def test_with_no_frames_at_all_the_card_is_an_invitation(client):
    card = _card(client)
    assert "No frames yet" in card
    # Two roads: a screen you already own, and the kit.
    assert 'id="fr-view-url"' in card and "/view" in card
    assert "Featherframe-Setup" in card
    assert "label on the back" in card             # a sold kit's network is locked (W-1261)
    # Not an apology, and not the old note.
    assert "hasn't checked in yet" not in card
    assert "class=\"fr-list\"" not in card


def test_save_sits_on_the_right_of_a_row_and_remove_on_the_left(client):
    """As the household form's own Save does."""
    _populate(client)
    actions = _row(_card(client), GRAY["X-Device-Id"]).split('class="fr-actions"')[1]
    assert actions.index('data-fr-action="forget"') < actions.index('data-fr-action="save"')


def test_the_frames_list_is_flush_in_its_card(client):
    """No padding of the card's own above the first row or below the last: a
    row's hover background reaches the card's edge, clipped to its radius."""
    css = client.get("/").text.split("</style>")[0]
    assert "#frames-card { overflow:hidden; }" in css
    assert "#frames-card section.sec { padding:0 26px; }" in css
    assert "#frames-card section.sec { padding:0 16px; }" in css   # at 375 px


# -- per-frame endpoints ------------------------------------------------------
def test_each_frame_has_its_own_preview(client):
    _populate(client)
    for frame_id in (GRAY["X-Device-Id"], COLOUR["X-Device-Id"], "PAGE-TEST"):
        r = client.get(f"/api/frames/{frame_id}/preview.png")
        assert r.status_code == 200, frame_id
        assert r.content[:4] == b"\x89PNG"
    assert client.get("/api/frames/ZZ:ZZ/preview.png").status_code == 404
    # The picker under the plate points at them, one chip per frame.
    svc = client.app.state.service
    html = client.get("/").text
    pick = html.split('id="frame-pick"')[1].split("</div>")[0]
    for frame_id in (GRAY["X-Device-Id"], COLOUR["X-Device-Id"], "PAGE-TEST"):
        assert f'data-src="{_listed(svc, frame_id)["preview_url"]}"' in pick, frame_id
    assert 'data-pick=' in pick


def test_the_preview_is_upright_and_fills_its_box_for_every_frame(client):
    """The preview is the picture as that frame draws it — never the device's
    canvas shape or its rotation, which would letterbox the portrait sheet."""
    from io import BytesIO
    from PIL import Image
    _populate(client)

    def size(frame_id):
        r = client.get(f"/api/frames/{frame_id}/preview.png")
        assert r.status_code == 200, frame_id
        return Image.open(BytesIO(r.content)).size

    for frame_id in (GRAY["X-Device-Id"], COLOUR["X-Device-Id"], TRMNL_X["ID"],
                     KOBO["ID"], "PAGE-TEST"):
        w, h = size(frame_id)
        assert h > w, frame_id                       # upright, every one of them
    # A TRMNL X hangs on its side; its preview is that glass stood up.
    assert size(TRMNL_X["ID"]) == (1404, 1872)
    # A tablet's window has no shape worth previewing: the sheet at 3:4.
    assert size("PAGE-TEST") == (1200, 1600)


def test_the_battery_endpoint_is_per_frame(client):
    svc = _populate(client)
    fid = GRAY["X-Device-Id"]
    body = client.get(f"/api/battery?hours=24&frame={fid}").json()
    assert body["hours"] == 24 and body["items"]
    assert body["items"][-1]["voltage"] == pytest.approx(3.95)
    # The colour kit reported no voltage, so it has no line of its own.
    assert client.get(f"/api/battery?frame={COLOUR['X-Device-Id']}").json()["items"] == []
    assert svc.db.battery_history("2000-01-01", fid)


def test_the_row_carries_that_frames_health(client):
    """The Health card is gone: one device-list row per frame, with its dot,
    its badges and its three readings, opening onto the same Details."""
    _populate(client)
    html = client.get("/").text
    assert 'id="health-card"' not in html and "hl-list" not in html
    card = _card(client)
    gray = _row(card, GRAY["X-Device-Id"])
    # collapsed: the dot, the readings
    assert '<span class="d good" data-h="dot">' in gray
    # …on USB, so its battery column is empty — the reading is a battery's
    assert 'data-h="batt-wrap" data-spark-host tabindex="0" ' \
           'aria-label="Battery" hidden>' in gray and "72%" not in gray
    assert 'data-h="wifi-wrap"' in gray and "Good · -61 dBm" in gray
    assert re.search(r'data-h="seen-text" data-ts="\d+">just now<', gray)
    # open: Details is what this frame reported about itself, and only that —
    # the battery and the Wi-Fi are already on the row above.
    assert "2026.09.20" in gray and GRAY["X-Board"] in gray and ">Frame ID<" in gray
    for repeated in ('data-h="spark"', 'class="trend"', 'class="vitals"',
                     "<span>Power</span>", "<span>Wi-Fi</span>"):
        assert repeated not in gray, repeated
    # a screen that reports no Wi-Fi leaves that column empty, and says so
    kobo = _row(card, KOBO["ID"])
    assert 'data-h="wifi-wrap" hidden' in kobo
    # and no setting is anywhere near the metadata
    for field in FRAME_FIELDS:
        assert f'name="{field}"' not in card


def test_an_overdue_or_flat_frame_wears_a_badge_not_a_banner(client):
    from datetime import timedelta
    svc = _populate(client)
    svc._clock = (lambda real=svc._clock: lambda: real() + timedelta(days=1))()
    gray = _row(_card(client), GRAY["X-Device-Id"])
    assert '<span class="badge warn" data-h="overdue" >Overdue</span>' in gray
    assert '<span class="d warn" data-h="dot">' in gray
    assert 'id="batt-banners"' not in client.get("/").text


def test_a_tab_that_is_not_open_is_grey_not_green(client):
    from datetime import timedelta
    svc = _populate(client)
    assert _listed(svc, "PAGE-TEST")["card"]["state"] == "good"
    svc._clock = (lambda real=svc._clock: lambda: real() + timedelta(minutes=5))()
    page = _listed(svc, "PAGE-TEST")["card"]
    assert page["overdue"] is False and page["state"] == "off"


# -- the words on the page ----------------------------------------------------
GONE = ("Shows", "Check every", "Wake interval", "Turned", "Look",
        "Dark in quiet hours", "updates from here too",
        "Any screen can be set to show it", "a few hours apart suits it",
        "0 shows every species")


def test_the_copy_that_was_cut_is_nowhere_on_the_page(client):
    _populate(client)
    html = client.get("/").text
    for gone in GONE:
        assert gone not in html, gone


def test_a_frames_settings_are_named_plainly(client):
    _populate(client)
    gray = _row(_card(client), GRAY["X-Device-Id"])
    for label in (">Name<", ">Content<", ">Rotation<", ">Power<", ">Update interval<",
                  ">Mat inset (%)<", ">Mat offset (px)<", ">Reset to defaults<"):
        assert label in gray, label
    assert ">Individual detections<" in gray and ">Collage<" in gray
    assert ">USB<" in gray and ">Battery<" in gray
    assert ">Every 15 minutes<" in gray
    # A name explains itself; only the mat rows and a screen with no reported
    # size carry a hint at all (the Update interval's is empty until the row
    # shows the collage).
    assert gray.count('class="hint"') == 4
    assert 'data-fr-interval-hint></div>' in gray
    kobo = _row(_card(client), KOBO["ID"])
    assert ">Screen size<" in kobo
    assert "This device doesn\u2019t report its screen size." in kobo or \
           "This device doesn't report its screen size. Enter it in pixels for " \
           "a sharper image." in kobo


def test_update_interval_is_a_battery_frames_alone(client):
    """On USB a kit takes a change at once, so the row is hidden and posts
    nothing; on a battery it is the wake interval (W-906)."""
    svc = _populate(client)
    fid = GRAY["X-Device-Id"]
    row = _row(_card(client), fid)
    assert row.count(">Update interval<") == 1
    assert 'data-fr-interval hidden>' in row
    assert 'data-f="device_poll_seconds"' not in row and ">Instant<" not in row
    assert client.post(f"/api/frames/{fid}",
                       json={"power_mode": "sleep", "wake_interval_minutes": 30}).json()["ok"]
    own = svc.frames.get(fid)["set"]
    assert own["wake_interval_minutes"] == 30 and "device_poll_seconds" not in own
    row = _row(_card(client), fid)
    assert 'data-fr-interval >' in row and '<option value="30" selected>' in row


# -- the household's Collage section ------------------------------------------
def _sections(client) -> list:
    import re
    # The two groups' headings and the Settings card's rows, in page order (W-878).
    return re.findall(r'<h2 class="grp-title">([^<]*)|<h3 class="set-name">([^<]*)', client.get("/").text)


def _section(html: str, key: str) -> str:
    """One row of the Settings card, open or not."""
    return html.split(f'id="set-{key}"')[1].split('<details class="disc set')[0]


def test_add_over_usb_is_in_the_frames_menu(client):
    _populate(client)
    head = client.get("/").text.split('<div class="grp-head">')[1].split('id="frames-card"')[0]
    assert '<h2 class="grp-title">Frames</h2>' in head
    assert 'role="menu" hidden' in head and ">USB firmware update</button>" in head and ">Check for updates</button>" in head
    assert 'href="https://featherframe.app/#waitlist"' in head and ">Buy a frame<" in head
    assert 'href="https://featherframe.app/help/build"' in head and ">DIY instructions<" in head


def test_the_household_sections_read_in_order(client):
    _populate(client)
    names = [(a or b).strip() for a, b in _sections(client)]
    # Frames first, then one Settings card, its rows in this order (W-878).
    assert names == ["Frames", "Settings", "General", "Detection source", "Illustrations",
                     "Collage", "AI image generation", "Generated illustrations",
                     "Generated collages"]
    assert "Quiet hours" not in names                 # it is a row in Collage


def test_the_collage_section_carries_quiet_hours_and_no_preamble(client):
    _populate(client)
    sec = _section(client.get("/").text, "collage")
    assert 'class="intro"' not in sec
    assert ">Update interval<" in sec and ">Species limit<" in sec
    # It says which frames it is for: the interval means nothing to a frame
    # on individual detections (W-906).
    assert "How frequently collage-only frames update during the day." in sec
    assert "The most species shown in one collage" in sec
    # The interval is a dropdown of the intervals an owner picks.
    every = sec.split('name="collage_interval_hours"')[1].split("</select>")[0]
    assert [">Every hour<", ">Every 4 hours<", ">Every 6 hours<",
            ">Every 12 hours<", ">Every 24 hours<"] == [o for o in
            (">Every hour<", ">Every 4 hours<", ">Every 6 hours<",
             ">Every 12 hours<", ">Every 24 hours<") if o in every]
    # Quiet hours is the overnight collage, so it lives here — as the mode and
    # its custom window, and nothing else to switch on.
    assert ">Quiet hours<" in sec
    assert "No new pictures overnight. Frames showing individual detections " \
           "switch to the day\u2019s collage." in sec
    assert 'name="quiet_hours_mode"' in sec and 'name="quiet_hours_start"' in sec
    assert 'name="quiet_hours_render_collage"' not in client.get("/").text
    # The AI collage is here, always on offer.
    assert 'name="collage_generated"' in sec
    assert ">Generate collages<" in sec
    assert "menagerie" not in client.get("/").text.lower()
    # Its branch is a dropdown, named so it cannot be read as anything else.
    assert '<select class="sel cselect-native" id="f-branch" name="collage_branch">' in sec
    assert ">Tree branch</label>" in sec
    ig = _section(client.get("/").text, "imagegen")
    # The AI section opens with the master switch; the two feature switches stay
    # in their own sections (W-938).
    assert 'name="imagegen_enabled"' in ig
    assert 'name="collage_generated"' not in ig and 'name="illustrations_generated"' not in ig


def _timings(html: str) -> dict:
    """Which of the Collage section's two timings are shown, in its summary
    and as rows."""
    sec = _section(html, "collage")
    head, body = sec.split("</summary>", 1)
    out = {}
    for key in ("interval", "quiet"):
        part = head.split(f'data-timing="{key}" ')[1][:6]
        row = body.split(f'data-timing="{key}" ')[1][:6]
        assert part.startswith("hidden") == row.startswith("hidden"), key
        out[key] = not part.startswith("hidden")
    return out


def test_the_collage_says_only_the_timings_its_frames_follow(client):
    """The interval is only a collage frame's; quiet hours only switch a
    frame on individual detections to the collage. The section shows each
    only while such a frame has been added (W-906)."""
    svc = client.app.state.service
    # No frame yet: nothing to leave out.
    assert _timings(client.get("/").text) == {"interval": True, "quiet": True}
    client.get("/api/frame", headers=GRAY)
    client.post("/api/frames", data={"id": GRAY["X-Device-Id"], "action": "add"})
    gray = GRAY["X-Device-Id"]
    client.post(f"/api/frames/{gray}", json={"shows": "plates"})
    html = client.get("/").text
    assert _timings(html) == {"interval": False, "quiet": True}
    summary = _section(html, "collage").split("</summary>")[0]
    assert '<span class="v-part" data-timing="quiet" >Sunset → Sunrise</span>' in summary
    # Moved onto the collage: the save's answer says so, for the page to follow.
    out = client.post(f"/api/frames/{gray}", json={"shows": "collage"}).json()
    assert out["timings"] == {"interval": True, "quiet": False}
    assert _timings(client.get("/").text) == {"interval": True, "quiet": False}
    assert svc.status()["frames"]["timings"] == {"interval": True, "quiet": False}
    # One of each: both, and a hidden one keeps its value all along.
    client.get("/api/frame", headers=COLOUR)
    client.post("/api/frames", data={"id": COLOUR["X-Device-Id"], "action": "add"})
    client.post(f"/api/frames/{COLOUR['X-Device-Id']}", json={"shows": "plates"})
    assert _timings(client.get("/").text) == {"interval": True, "quiet": True}
    # Quiet hours off on a household that needs them: said, not left blank.
    client.post("/settings", data={"section": "collage", "quiet_hours_mode": "off"})
    summary = _section(client.get("/").text, "collage").split("</summary>")[0]
    assert '<span class="v-part" data-timing="quiet" >Quiet hours off</span>' in summary
    # An ignored frame is not one the household has.
    client.post("/api/frames", data={"id": COLOUR["X-Device-Id"], "action": "ignore"})
    assert _timings(client.get("/").text) == {"interval": True, "quiet": False}


def test_a_stored_interval_the_menu_does_not_offer_is_still_shown(client):
    """Nothing is silently changed under an owner who set an odd number."""
    svc = _populate(client)
    svc.config.collage_interval_hours = 3
    every = (client.get("/").text.split('name="collage_interval_hours"')[1]
             .split("</select>")[0])
    assert '<option value="3" selected>Every 3 hours</option>' in every


def test_an_empty_species_limit_is_no_limit(client):
    svc = _populate(client)
    r = client.post("/settings", data={"collage_species_max": "",
                                       "collage_interval_hours": "8"},
                    follow_redirects=False)
    assert r.status_code == 303 and svc.config.collage_species_max == 0
    field = client.get("/").text.split('id="f-review-max"')[1].split(">")[0]
    assert 'placeholder="No limit"' in field and 'value=""' in field
    client.post("/settings", data={"collage_species_max": "12",
                                   "collage_interval_hours": "8"}, follow_redirects=False)
    assert svc.config.collage_species_max == 12
    assert 'value="12"' in client.get("/").text.split('id="f-review-max"')[1].split(">")[0]


# -- the shims are gone -------------------------------------------------------
def test_no_step_three_shims_are_left(client):
    """Every `# W-833 step 3` shim was a single-frame view of a many-frame
    server. None may survive this step."""
    server = Path(__file__).resolve().parents[1]
    hits = [str(p.relative_to(server)) for p in
            list(server.glob("featherframe/**/*.py")) + list(server.glob("templates/*.html"))
            if "W-833 step 3" in p.read_text()]
    assert hits == []
    svc = client.app.state.service
    for gone in ("frames_view", "page_config", "update_page_frame", "_first_kit",
                 "viewer_rows", "panel_notices"):
        assert not hasattr(svc, gone), gone
    for gone in ("device", "frame_card", "panel_notices"):
        assert gone not in svc.status(), gone


def test_a_closed_browser_tab_is_not_a_frame_in_trouble(client):
    """A kit or a TRMNL that stops asking is overdue; a page last open
    yesterday was just closed."""
    from datetime import timedelta
    svc = _populate(client)
    svc._clock = (lambda real=svc._clock: lambda: real() + timedelta(days=1))()
    assert _listed(svc, "PAGE-TEST")["card"]["overdue"] is False
    assert _listed(svc, GRAY["X-Device-Id"])["card"]["overdue"] is True


# -- W-861: one save model, and Tools that say what they act on -----------------
def test_nothing_is_saved_until_something_changed(client):
    _populate(client)
    html = client.get("/").text
    # Each section's Save row appears only once that section changed (W-878).
    assert html.count('<div class="set-foot" hidden>') == 4
    assert 'id="save-btn"' not in html
    row = _row(html, GRAY["X-Device-Id"])
    assert 'data-fr-action="save" disabled' in row and "data-fr-unsaved hidden" in row
    # Every stored secret, email and password is the same ✓ / ✕ row.
    assert html.count('class="btn icon primary key-ok"') == 4
    # A switch saves when it is flipped: it has no Save of its own.
    assert html.count('data-instant ') == 4      # + the AI master switch (W-938)


def test_the_tools_follow_the_previewed_frames_picture(client):
    svc = _populate(client)
    html = client.get("/").text
    for fr in svc.frames_list():
        assert f'data-pick="{escape(fr["id"])}"' not in html or \
            f'data-picture="{fr["picture"]}"' in html
    assert 'For every frame showing individual detections.' in html
    assert 'For every frame showing the collage.' in html
    assert html.count('data-for="plates"') >= 4 and 'data-for="collage"' in html


def test_the_blocklist_is_named_and_counted_with_the_source(client):
    svc = client.app.state.service
    svc.config.species_blocklist = ["House Sparrow", "European Starling"]
    svc.update_config(svc.config)
    html = client.get("/").text
    src = _section(html, "source")
    assert "<span>Blocked species</span>" in src and ">2</span>" in src
    assert ">Advanced<" not in src


# -- W-878: one form per section --------------------------------------------------
def test_a_section_saves_only_its_own_fields(client):
    svc = _populate(client)
    svc.config.imagegen_enabled = True
    svc.config.firmware_auto_update = True
    svc.config.species_blocklist = ["House Sparrow"]
    svc.update_config(svc.config)
    # The Collage section posts its fields; a switch it does not carry, and the
    # blocklist in another section, keep what is stored.
    r = client.post("/settings", data={"section": "collage", "collage_interval_hours": "4",
                                       "quiet_hours_mode": "off"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("&open=collage")
    assert svc.config.collage_interval_hours == 4
    assert svc.config.imagegen_enabled and svc.config.firmware_auto_update
    assert svc.config.species_blocklist == ["House Sparrow"]
    # A switch flipped off posts its hidden 0 alone; flipped on, 0 then 1.
    client.post("/settings", data={"firmware_auto_update": "0"})
    assert svc.config.firmware_auto_update is False
    client.post("/settings", data={"firmware_auto_update": ["0", "1"]})
    assert svc.config.firmware_auto_update is True


def test_a_section_value_says_what_is_set(client):
    svc = _populate(client)
    svc.config.quiet_hours_mode = "custom"
    svc.config.quiet_hours_start, svc.config.quiet_hours_end = "22:00", "06:30"
    svc.config.region = "europe"
    svc.update_config(svc.config)
    html = client.get("/").text
    summary = lambda key: html.split(f'id="set-{key}"')[1].split("</summary>")[0]
    assert '<span class="v-part">Gould</span><span class="v-part">Europe</span>' in summary("illustrations")
    assert ('<span class="v-part" data-timing="interval" >Every 6 hours</span>'
            '<span class="v-part" data-timing="quiet" >10:00 PM → 6:30 AM</span>') in summary("collage")
    assert ">No API key<" in summary("imagegen")
