from cassini.cdse import query_and_sort


def test_optical_filters_and_sorts_by_cloud():
    query, sortby = query_and_sort("sentinel-2-l2a", 30)
    assert query == {"eo:cloud_cover": {"lte": 30}}
    assert sortby[0]["field"] == "properties.eo:cloud_cover"


def test_radar_never_gets_cloud_filter():
    # SAR items have no eo:cloud_cover; a filter would silently drop every scene
    query, sortby = query_and_sort("sentinel-1-grd", 30)
    assert query is None
    assert sortby[0]["field"] == "properties.datetime"


def test_no_cloud_flag_sorts_newest_first():
    assert query_and_sort("sentinel-2-l2a", None) == (
        None,
        [{"field": "properties.datetime", "direction": "desc"}],
    )
