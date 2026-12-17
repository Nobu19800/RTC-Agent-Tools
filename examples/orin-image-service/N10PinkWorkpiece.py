"""Detect the pink rectangular workpiece in the N10-W02 pickup region."""

import json
import os
from pathlib import Path

import cv2
import numpy as np


IMAGE_SIZE = (1920, 1080)
ROI = (120, 550, 570, 1030)


def locate(image, calibration=None):
    """Find the projected center of the top face in full-image pixels."""
    if image.shape[1::-1] != IMAGE_SIZE:
        raise ValueError('unexpected camera resolution')
    x0, y0, x1, y1 = ROI
    hull = None
    if calibration is not None:
        hull = cv2.convexHull(np.asarray(calibration['pixels'], dtype=np.float32))
        x0, y0, width, height = cv2.boundingRect(hull)
        x1, y1 = x0 + width, y0 + height
        if not (0 <= x0 < x1 <= IMAGE_SIZE[0] and 0 <= y0 < y1 <= IMAGE_SIZE[1]):
            raise ValueError('calibration region outside camera image')
    blue, green, red = cv2.split(image[y0:y1, x0:x1].astype(np.int16))
    if hull is None:
        pink = ((red >= 190) & (red - green >= 28) & (red - blue >= 18)
                & (green >= 155) & (blue >= 145))
    else:
        pink = (red >= 135) & (red - green >= 65) & (red - blue >= 65)
    mask = cv2.morphologyEx(pink.astype(np.uint8), cv2.MORPH_CLOSE,
                           np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if not 10000 <= area <= 85000:
            continue
        x, y, width, height = cv2.boundingRect(contour)
        if x <= 0 or y <= 0 or x + width >= x1 - x0 or y + height >= y1 - y0:
            continue
        short, long = sorted(cv2.minAreaRect(contour)[1])
        if short <= 0 or not 1.4 <= long / short <= 3.2:
            continue
        corners = cv2.approxPolyDP(contour, 0.025 * cv2.arcLength(contour, True), True)
        if len(corners) != 4 or not cv2.isContourConvex(corners):
            continue
        a, b, c, d = corners.reshape(4, 2).astype(float)
        # The projected diagonals intersect at the physical top-face center.
        t, _ = np.linalg.solve(np.column_stack((c - a, b - d)), b - a)
        candidates.append((tuple(a + t * (c - a) + (x0, y0)), min(1.0, area / (short * long))))
    return candidates[0] if len(candidates) == 1 else None


def work0_position(pixel, filename):
    """Map the plane of the top face to Work0, then use the taught center Z."""
    config = filename if isinstance(filename, dict) else json.loads(
        Path(filename).read_text(encoding='utf-8'))
    pixels = np.asarray(config['pixels'], dtype=np.float64)
    xy = np.asarray(config['work0_xy_m'], dtype=np.float64)
    if (pixels.ndim != 2 or pixels.shape[1] != 2 or len(pixels) < 4
            or pixels.shape != xy.shape or not np.isfinite(pixels).all()
            or not np.isfinite(xy).all()):
        raise ValueError('invalid planar correspondences')
    hull = cv2.convexHull(pixels.astype(np.float32))
    transform, _ = cv2.findHomography(pixels, xy)
    if transform is None or not np.isfinite(transform).all():
        raise ValueError('degenerate planar calibration')
    check_pixel = tuple(map(float, config['check_pixel']))
    check_xy = np.asarray(config['check_work0_xy_m'], dtype=float)
    tolerance = float(config['max_check_error_m'])
    center_z = float(config['workpiece_center_z_m'])
    if (len(check_pixel) != 2 or check_xy.shape != (2,)
            or not np.isfinite([*check_pixel, *check_xy, tolerance, center_z]).all()
            or tolerance <= 0
            or cv2.pointPolygonTest(hull, check_pixel, False) < 0):
        raise ValueError('invalid independent calibration check')

    def project(point):
        value = transform @ np.array([*point, 1.0])
        if abs(value[2]) < 1e-12:
            raise ValueError('point outside finite mapping')
        return value[:2] / value[2]

    if np.linalg.norm(project(check_pixel) - check_xy) > tolerance:
        raise ValueError('independent calibration check failed')
    if cv2.pointPolygonTest(hull, tuple(map(float, pixel)), False) < 0:
        return None
    return (*map(float, project(pixel)), center_z)


def inspect(image_bytes, work_id):
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('camera image could not be decoded')
    filename = os.environ.get('CONVEYOR_IMAGE_WORK0_CALIBRATION')
    calibration = json.loads(Path(filename).read_text(encoding='utf-8')) if filename else None
    detection = locate(image, calibration)
    if detection is None:
        return False, 'no_unique_pink_workpiece', 0.0, None
    pixel, score = detection
    position = work0_position(pixel, calibration) if calibration else None
    return True, 'pink_workpiece', score, position
