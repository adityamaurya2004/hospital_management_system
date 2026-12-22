"""Reusable private ReportLab PDF generation and secure delivery helpers."""

from pathlib import Path
from xml.sax.saxutils import escape
from django.conf import settings
from django.http import FileResponse, Http404
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TEAL_PRIMARY = colors.HexColor('#0F766E')
TEAL_LIGHT = colors.HexColor('#F0FDFA')
SLATE_DARK = colors.HexColor('#0F172A')
SLATE_MUTED = colors.HexColor('#475569')
BORDER_GRAY = colors.HexColor('#CBD5E1')
ROW_ALT = colors.HexColor('#F8FAFC')


def get_private_storage_path(subfolder: str, filename: str) -> Path:
    """Resolve and ensure a safe path inside PRIVATE_MEDIA_ROOT."""
    root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    target_dir = (root / subfolder).resolve()
    if root not in target_dir.parents and target_dir != root:
        raise ValueError('Invalid storage subfolder.')
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    full_path = (target_dir / safe_name).resolve()
    if target_dir not in full_path.parents:
        raise ValueError('Invalid PDF filename.')
    return full_path


def resolve_private_file(stored_path: str) -> Path:
    """Resolve an existing private file safely, preventing path traversal."""
    if not stored_path:
        raise Http404('Document not available.')
    root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    candidate = Path(stored_path)
    if not candidate.is_absolute():
        candidate = (root / candidate).resolve()
    else:
        candidate = candidate.resolve()
    if root not in candidate.parents:
        raise Http404('Invalid document path.')
    if not candidate.exists() or not candidate.is_file():
        raise Http404('Requested document file was not found.')
    return candidate


def serve_private_pdf(stored_path: str, download_name: str, as_attachment: bool = True) -> FileResponse:
    """Serve a private PDF document via authenticated FileResponse."""
    path = resolve_private_file(stored_path)
    content_type = 'application/pdf'
    lower = path.suffix.lower()
    if lower in {'.png'}:
        content_type = 'image/png'
    elif lower in {'.jpg', '.jpeg'}:
        content_type = 'image/jpeg'

    response = FileResponse(open(path, 'rb'), content_type=content_type, as_attachment=as_attachment, filename=download_name)
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'no-store, private'
    return response


def render_hospital_pdf(
    *,
    subfolder: str,
    filename: str,
    document_title: str,
    document_subtitle: str,
    metadata_rows: list[tuple[str, str]],
    sections: list[dict],
    footer_note: str = '',
) -> str:
    """
    Generate a styled hospital PDF inside PRIVATE_MEDIA_ROOT and return its relative path.

    Each section dict supports:
    - {'heading': str, 'type': 'kv', 'rows': [(label, value), ...]}
    - {'heading': str, 'type': 'table', 'headers': [...], 'rows': [[...], ...]}
    - {'heading': str, 'type': 'text', 'body': str}
    """
    from accounts.models import HospitalSettings

    hospital = HospitalSettings.get_solo()
    full_path = get_private_storage_path(subfolder, filename)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('HmsTitle', parent=styles['Heading1'], fontSize=16, leading=20, textColor=colors.white, spaceAfter=2)
    sub_style = ParagraphStyle('HmsSub', parent=styles['Normal'], fontSize=9, leading=12, textColor=colors.HexColor('#CCFBF1'))
    doc_title_style = ParagraphStyle('DocTitle', parent=styles['Heading2'], fontSize=13, leading=16, textColor=TEAL_PRIMARY, spaceBefore=6, spaceAfter=4)
    sec_heading_style = ParagraphStyle('SecHead', parent=styles['Heading3'], fontSize=10.5, leading=14, textColor=SLATE_DARK, spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle('HmsBody', parent=styles['Normal'], fontSize=9.2, leading=13, textColor=SLATE_DARK)
    label_style = ParagraphStyle('HmsLabel', parent=styles['Normal'], fontSize=8.8, leading=12, textColor=SLATE_MUTED)
    footer_style = ParagraphStyle('HmsFooter', parent=styles['Normal'], fontSize=8, leading=11, textColor=SLATE_MUTED)

    doc = SimpleDocTemplate(
        str(full_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    story = []

    # Header banner
    contact_line = f'{hospital.address}, {hospital.city} | Call: {hospital.calling_number} | Email: {hospital.email}'
    header_table = Table(
        [[
            Paragraph(escape(hospital.hospital_name), title_style),
        ], [
            Paragraph(escape(f'{hospital.tagline}  •  {contact_line}'), sub_style),
        ]],
        colWidths=[178 * mm],
    )
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), TEAL_PRIMARY),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (0, 0), 8),
        ('BOTTOMPADDING', (0, 1), (0, 1), 8),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 6))

    story.append(Paragraph(escape(document_title), doc_title_style))
    if document_subtitle:
        story.append(Paragraph(escape(document_subtitle), label_style))
    story.append(Spacer(1, 6))

    # Metadata grid (2 key-value pairs per row)
    if metadata_rows:
        grid_data = []
        for idx in range(0, len(metadata_rows), 2):
            left_k, left_v = metadata_rows[idx]
            if idx + 1 < len(metadata_rows):
                right_k, right_v = metadata_rows[idx + 1]
            else:
                right_k, right_v = '', ''
            grid_data.append([
                Paragraph(f'<b>{escape(str(left_k))}:</b> {escape(str(left_v))}', body_style),
                Paragraph(f'<b>{escape(str(right_k))}:</b> {escape(str(right_v))}' if right_k else '', body_style),
            ])
        meta_table = Table(grid_data, colWidths=[89 * mm, 89 * mm])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), TEAL_LIGHT),
            ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
            ('INNERGRID', (0, 0), (-1, -1), 0.25, BORDER_GRAY),
            ('LEFTPADDING', (0, 0), (-1, -1), 7),
            ('RIGHTPADDING', (0, 0), (-1, -1), 7),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 6))

    # Content sections
    for section in sections:
        heading = section.get('heading')
        if heading:
            story.append(Paragraph(escape(heading), sec_heading_style))

        sec_type = section.get('type', 'text')
        if sec_type == 'text':
            text_html = escape(str(section.get('body') or '—')).replace('\n', '<br/>')
            story.append(Paragraph(text_html, body_style))
            story.append(Spacer(1, 4))
        elif sec_type == 'kv':
            rows = [
                [
                    Paragraph(f'<b>{escape(str(k))}</b>', label_style),
                    Paragraph(escape(str(v or '—')).replace('\n', '<br/>'), body_style),
                ]
                for k, v in section.get('rows', [])
            ]
            if rows:
                tbl = Table(rows, colWidths=[52 * mm, 126 * mm])
                tbl.setStyle(TableStyle([
                    ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, BORDER_GRAY),
                    ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, ROW_ALT]),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                story.append(tbl)
                story.append(Spacer(1, 4))
        elif sec_type == 'table':
            headers = section.get('headers', [])
            rows = section.get('rows', [])
            if headers:
                table_data = [[Paragraph(f'<b>{escape(str(h))}</b>', ParagraphStyle('Th', parent=body_style, textColor=colors.white)) for h in headers]]
                for row in rows:
                    table_data.append([Paragraph(escape(str(cell)), body_style) for cell in row])
                col_w = 178 * mm / max(1, len(headers))
                tbl = Table(table_data, colWidths=[col_w] * len(headers), repeatRows=1)
                tbl.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), TEAL_PRIMARY),
                    ('BOX', (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ('INNERGRID', (0, 0), (-1, -1), 0.25, BORDER_GRAY),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 5),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                story.append(tbl)
                story.append(Spacer(1, 4))

    story.append(Spacer(1, 10))
    generated_ts = timezone.localtime().strftime('%d %b %Y, %I:%M %p')
    default_footer = (
        f'Generated by {hospital.hospital_name} HMS on {generated_ts}. '
        f'Official Contact: {hospital.calling_number} | WhatsApp: {hospital.whatsapp_number}.'
    )
    story.append(Paragraph(escape(footer_note or default_footer), footer_style))

    doc.build(story)
    return f'{subfolder}/{full_path.name}'
