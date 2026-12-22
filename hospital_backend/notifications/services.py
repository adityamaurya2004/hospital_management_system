"""Email formatting, patient-isolation guard, and background dispatch service."""

import logging
import threading
import time
from html import escape
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import close_old_connections
from django.utils import timezone

from accounts.models import HospitalSettings
from config.pdf import resolve_private_file
from .models import EmailNotification

logger = logging.getLogger(__name__)


def _build_email_content(
    *,
    hospital: HospitalSettings,
    recipient_name: str,
    patient_uhid: str,
    reference_number: str,
    heading: str,
    intro: str,
    details: list[tuple[str, str]],
    footer_note: str = '',
) -> tuple[str, str]:
    now_str = timezone.localtime().strftime('%d %b %Y, %I:%M %p')
    lines = [
        f'{hospital.hospital_name}',
        f'{hospital.tagline}',
        '-' * 48,
        heading,
        '',
        f'Dear {recipient_name},',
        '',
        intro,
        '',
    ]
    if patient_uhid:
        lines.append(f'Patient ID (UHID): {patient_uhid}')
    if reference_number:
        lines.append(f'Reference Number: {reference_number}')
    lines.append(f'Date & Time: {now_str}')
    if details:
        lines.append('')
        for label, value in details:
            lines.append(f'- {label}: {value}')
    if footer_note:
        lines.extend(['', footer_note])
    lines.extend([
        '',
        '-' * 48,
        f'{hospital.hospital_name}',
        f'{hospital.address}, {hospital.city}, {hospital.state} {hospital.postal_code}',
        f'Phone: {hospital.calling_number} | WhatsApp: {hospital.whatsapp_number} | Email: {hospital.email}',
    ])
    text_body = '\n'.join(lines)

    detail_rows_html = ''.join(
        f'<tr><td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#475569;font-weight:600;width:38%;">{escape(str(k))}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#0f172a;">{escape(str(v))}</td></tr>'
        for k, v in details
    )
    meta_html = ''
    if patient_uhid:
        meta_html += f'<div><strong>Patient ID (UHID):</strong> {escape(patient_uhid)}</div>'
    if reference_number:
        meta_html += f'<div><strong>Reference No:</strong> {escape(reference_number)}</div>'
    meta_html += f'<div><strong>Date &amp; Time:</strong> {escape(now_str)}</div>'

    html_body = f"""
    <div style="font-family:Arial,Helvetica,sans-serif;background:#f8fafc;padding:24px;color:#0f172a;">
      <div style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
        <div style="background:#0f766e;color:#ffffff;padding:20px 24px;">
          <div style="font-size:20px;font-weight:700;">{escape(hospital.hospital_name)}</div>
          <div style="font-size:12px;color:#ccfbf1;margin-top:4px;">{escape(hospital.tagline)}</div>
        </div>
        <div style="padding:24px;">
          <h2 style="margin:0 0 12px;color:#0f766e;font-size:18px;">{escape(heading)}</h2>
          <p style="margin:0 0 14px;line-height:1.5;">Dear <strong>{escape(recipient_name)}</strong>,</p>
          <p style="margin:0 0 16px;line-height:1.6;color:#334155;">{escape(intro)}</p>
          <div style="background:#f0fdfa;border:1px solid #99f6e4;border-radius:8px;padding:12px 14px;font-size:13px;line-height:1.6;margin-bottom:16px;">
            {meta_html}
          </div>
          {f'<table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px;">{detail_rows_html}</table>' if detail_rows_html else ''}
          {f'<p style="font-size:13px;color:#475569;line-height:1.5;">{escape(footer_note)}</p>' if footer_note else ''}
        </div>
        <div style="background:#f1f5f9;padding:14px 24px;font-size:12px;color:#475569;border-top:1px solid #e2e8f0;">
          <div><strong>{escape(hospital.hospital_name)}</strong> &bull; {escape(hospital.address)}, {escape(hospital.city)}</div>
          <div style="margin-top:4px;">Calling: {escape(hospital.calling_number)} &bull; WhatsApp: {escape(hospital.whatsapp_number)} &bull; Email: {escape(hospital.email)}</div>
        </div>
      </div>
    </div>
    """
    return text_body, html_body


def dispatch_notification(notification_id) -> bool:
    """Send a single queued EmailNotification record and update status."""
    close_old_connections()
    notification = EmailNotification.objects.filter(pk=notification_id).first()
    if not notification:
        return False

    # Re-verify patient isolation before sending
    if notification.patient_id:
        patient_email = (notification.patient.email or '').strip().lower()
        if notification.recipient_email.strip().lower() != patient_email:
            notification.status = EmailNotification.Status.FAILED
            notification.last_error = 'Security block: recipient email mismatch with patient record.'
            notification.save(update_fields=['status', 'last_error', 'updated_at'])
            logger.error('Blocked cross-patient email attempt for notification %s', notification.id)
            return False

    try:
        msg = EmailMultiAlternatives(
            subject=notification.subject,
            body=notification.body_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[notification.recipient_email],
        )
        if notification.body_html:
            msg.alternatives = []
            msg.attach_alternative(notification.body_html, 'text/html')
        if notification.attachment_path:
            pdf_path = resolve_private_file(notification.attachment_path)
            filename = notification.attachment_filename or pdf_path.name
            with open(pdf_path, 'rb') as fh:
                msg.attach(filename, fh.read(), 'application/pdf')

        for attempt_idx in range(2):
            try:
                msg.send(fail_silently=False)
                break
            except (TimeoutError, OSError):
                if attempt_idx == 1:
                    raise
                time.sleep(1)

        notification.status = EmailNotification.Status.SENT
        notification.attempts += 1
        notification.sent_at = timezone.now()
        notification.last_error = ''
        notification.save(update_fields=['status', 'attempts', 'sent_at', 'last_error', 'updated_at'])
        return True
    except Exception as exc:
        notification.status = EmailNotification.Status.FAILED
        notification.attempts += 1
        notification.last_error = str(exc)[:1000]
        notification.save(update_fields=['status', 'attempts', 'last_error', 'updated_at'])
        logger.exception('Failed to dispatch email notification %s', notification.id)
        return False
    finally:
        close_old_connections()


def enqueue_email(
    *,
    recipient_email: str,
    recipient_name: str,
    event_type: str,
    subject: str,
    heading: str,
    intro: str,
    details: list[tuple[str, str]] | None = None,
    patient=None,
    authorized_doctor=None,
    patient_uhid_ref: str = '',
    reference_number: str = '',
    attachment_path: str = '',
    attachment_filename: str = '',
    footer_note: str = '',
    sync: bool | None = None,
) -> EmailNotification:
    """
    Create an EmailNotification audit row and dispatch via SMTP (synchronously in tests or
    when sync=True, asynchronously in a daemon thread when EMAIL_ASYNC=True).
    """
    clean_recipient = (recipient_email or '').strip().lower()
    if not clean_recipient:
        raise ValueError('Recipient email is required.')

    patient_uhid = patient_uhid_ref or ''
    if patient is not None:
        patient_email = (patient.email or '').strip().lower()
        if clean_recipient != patient_email:
            raise ValueError('Patient isolation violation: email recipient does not match patient email address.')
        patient_uhid = patient.uhid
    elif authorized_doctor is not None:
        doctor_email = (authorized_doctor.user.email or '').strip().lower()
        if clean_recipient != doctor_email:
            raise ValueError('Doctor isolation violation: email recipient does not match registered doctor email address.')

    hospital = HospitalSettings.get_solo()
    text_body, html_body = _build_email_content(
        hospital=hospital,
        recipient_name=recipient_name,
        patient_uhid=patient_uhid,
        reference_number=reference_number,
        heading=heading,
        intro=intro,
        details=details or [],
        footer_note=footer_note,
    )

    notification = EmailNotification.objects.create(
        recipient_email=clean_recipient,
        patient=patient,
        patient_uhid=patient_uhid,
        reference_number=reference_number,
        event_type=event_type,
        subject=f'{hospital.hospital_name} - {subject}',
        body_text=text_body,
        body_html=html_body,
        attachment_path=attachment_path,
        attachment_filename=attachment_filename,
    )

    should_run_sync = (not settings.EMAIL_ASYNC) if sync is None else sync
    if should_run_sync:
        dispatch_notification(notification.id)
        notification.refresh_from_db()
    else:
        thread = threading.Thread(
            target=dispatch_notification,
            args=(notification.id,),
            daemon=True,
        )
        thread.start()

    return notification
