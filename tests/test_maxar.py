from cassini.maxar import bbox_intersects


def test_overlapping_boxes():
    assert bbox_intersects((0, 0, 2, 2), (1, 1, 3, 3))


def test_touching_edge_counts():
    assert bbox_intersects((0, 0, 1, 1), (1, 0, 2, 1))


def test_disjoint_boxes():
    assert not bbox_intersects((0, 0, 1, 1), (2, 2, 3, 3))
    assert not bbox_intersects((0, 0, 1, 1), (0, 2, 1, 3))
