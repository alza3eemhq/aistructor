import cv2, numpy as np
from aistructor.perception.signspot import SignSpotter


def test_sign_groups_by_shape_and_colour():
    img = np.full((720, 1280, 3), (90, 110, 120), np.uint8)
    # warning: red triangle, white inside, point up
    pts = np.array([[1000, 100], [940, 200], [1060, 200]])
    cv2.fillPoly(img, [pts], (0, 0, 220)); cv2.fillPoly(img, [np.array([[1000, 125], [960, 190], [1040, 190]])], (255, 255, 255))
    # prohibition: red ring white inside
    cv2.circle(img, (1150, 300), 45, (0, 0, 220), -1); cv2.circle(img, (1150, 300), 33, (255, 255, 255), -1)
    # mandatory: blue disc
    cv2.circle(img, (800, 120), 40, (200, 60, 0), -1); cv2.arrowedLine(img, (800, 150), (800, 95), (255, 255, 255), 6)
    # tail light: filled red rectangle-ish blob, must be ignored
    cv2.ellipse(img, (700, 450), (30, 20), 0, 0, 360, (0, 0, 230), -1)
    # give way: point down
    cv2.fillPoly(img, [np.array([[600, 80], [720, 80], [660, 180]])], (0, 0, 220)); cv2.fillPoly(img, [np.array([[625, 95], [695, 95], [660, 160]])], (255, 255, 255))
    found = sorted(s.group for s in SignSpotter().spot(img))
    assert found == ["give_way", "mandatory", "prohibition", "warning"], found
