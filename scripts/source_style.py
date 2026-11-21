"""Opt-in source typography: preserve text/bond proportions under uniform scale."""
import math
import xml.etree.ElementTree as ET


def apply_source_style(xml, source, scale):
    style = source.get('style', {})
    pixels = style.get('label_font_size_px')
    if pixels is None:
        return xml, None
    if isinstance(pixels, bool) or not isinstance(pixels, (int, float)) or not math.isfinite(pixels) or pixels <= 0:
        raise ValueError('source.style.label_font_size_px must be positive font em size in ORIGINAL pixels')
    size = round(pixels * scale, 3)
    root = ET.fromstring(xml)
    root.set('LabelSize', str(size))
    family = style.get('font_family')
    if family:
        if not isinstance(family, str) or len(family) > 100 or any(ord(c) < 32 for c in family):
            raise ValueError('Invalid source font family')
        for font in root.findall('./fonttable/font'):
            if font.get('id') == '3':
                font.set('name', family)
    for text in root.iter('t'):
        for run in text.findall('s'):
            run.set('size', str(size))
    for name, attr in [('line_width_px','LineWidth'), ('bold_width_px','BoldWidth')]:
        if name in style:
            value = float(style[name])
            if not math.isfinite(value) or value <= 0:
                raise ValueError('Invalid source stroke width')
            root.set(attr, str(round(value * scale, 3)))
    if 'margin_width_px' in style:
        value = style['margin_width_px']
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError('source.style.margin_width_px must be a finite nonnegative width in ORIGINAL pixels')
        root.set('MarginWidth', str(round(value * scale, 3)))
    return '<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(root,encoding='unicode'), {'label_size_pt':size, 'source_scale':scale, 'font_family':family or 'Arial'}
