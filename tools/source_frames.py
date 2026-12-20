"""Read original images and versioned video-frame references without copies."""
import os
import sys

MARK='/.ad-ref-v1/'


def is_reference(path):
    return MARK in str(path)


def reader():
    if '/opt/ad_mining' not in sys.path:
        sys.path.append('/opt/ad_mining')
    import frame_reader
    return frame_reader


def stat(path):
    if not is_reference(path):
        return os.stat(path)
    ref=reader()
    if not ref.exists(str(path)):
        raise OSError('原始帧引用无效或源视频已变化: '+str(path))
    return os.stat(ref.source_path(str(path)))


def exists(path):
    if is_reference(path):
        return reader().exists(str(path))
    return os.path.isfile(path)


def read_bytes(path):
    if is_reference(path):
        with reader().binary(str(path)) as stream:
            return stream.read()
    with open(path,'rb') as stream:
        return stream.read()


def image(path):
    if is_reference(path):
        return reader().image(str(path))
    from PIL import Image
    return Image.open(path)


def bgr(path):
    if is_reference(path):
        return reader().bgr(str(path))
    import cv2
    return cv2.imread(str(path))
