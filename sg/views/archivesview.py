"""
The Archives view (archives.html), written from the volume rows that
volumes.py builds: parishes, their volumes by series, every volume as a
page strip with the people cited on it, and the farms most cited. Private
(holds names). The rows and their columns: docs/records.md, "Views".
"""
from sg.common import lineage
from sg.records import place_hierarchy
from sg.views import viewkit


# The row's fields, each with its public kind (sg/public.py, archive_row;
# docs/decisions.md, "The public build's rule"): what a year after the
# cutoff does there.
#   date     dates the citation: a later year drops it
#   label    the person's name and life years: a later death reads "† after"
#   source   names or links a source, whose years are a whole archive's or
#            collection's span: a later year blanks the field
#   private  never public (free text, edit notes): always blank
#   open     anything else: kept, and a later year drops the citation
# A field without a kind stops the public build.
FIELDS = {
    "person": "open", "label": "label", "kin": "open", "branch": "open", "lineage": "open",
    "event": "open", "event_date": "date", "event_place": "open", "tier": "open",
    "resourced": "source", "parish": "open", "archive_code": "open", "volume": "open",
    "series": "open", "vol": "open", "years": "date", "page": "open", "row": "open",
    "farm": "open", "plac_detail": "open", "image_id": "open", "image_no": "open",
    "shelf_image": "open", "shelf_how": "open",   # an image number at Riksarkivet, not a path
    "url": "source", "source_title": "source", "mh_volume": "source", "conflict": "open",
    "ra_code": "open", "code_from": "open", "series_name": "open", "place_id": "open",
    "place": "open", "village": "open", "place_from": "open", "notes": "private",
    "errata": "private", "mh_id": "open", "ra_years": "date", "ra_note": "source",
    "ra_viewer": "open", "ra_images": "open", "ra_nad": "open", "ra_pages": "open",
    "ra_image_count": "open", "ra_status": "open", "cited_as": "source",
    "lat": "open", "lon": "open", "lv": "open",
}


def write(rows, parishes, path, proband_label):
    """The Archives view (archives.html), one self-contained page, private
    (holds names; keep it in data/): parishes with their archive codes on a
    map and in a list, each parish's volumes by series, every volume as a
    page strip with the people cited on each page, and the farms most cited
    across volumes. A chosen parish zooms the map onto its farms and
    villages; a volume's "map" button shows its farms coloured by page, so
    the order the book walks through the parish can be seen. Linked both
    ways with the geography view."""
    data = [{k: r.get(k, "") or "" for k in FIELDS} for r in rows if r["tier"] != "tree"]
    hier = place_hierarchy.Hierarchy((r["event_place"], r["parish"] or None) for r in data if r["event_place"])
    for r in data:                               # places shown as the geography view shows them
        r["event_place"] = r["event_place"] and hier.label(r["event_place"], r["parish"] or None)
    page = viewkit.embed(HTML.replace("__NAV__", viewkit.nav("archives.html")).replace("__FOLDJS__", viewkit.FOLD_JS + viewkit.OFFLINE_JS),
                         dict(rows=data, parishes=parishes, proband=proband_label))
    path.write_text(page, encoding="utf-8")


HTML = viewkit.template("archives")
HTML = HTML.replace("__LINEAGE_DARK__", lineage.css_vars(dark=True)).replace("__LINEAGE__", lineage.css_vars())
