from __future__ import annotations

import hashlib
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from projects.models import Agreement, Contractor, ContractorActivityEvent, Homeowner, Invoice, Milestone
from projects.models_sms import SMSConsent, SMSConsentStatus


SMS_OPT_IN_DISCLOSURE = (
    "By opting in, you agree to receive MyHomeBro project updates by text message. "
    "Message frequency varies. Reply STOP to opt out or HELP for help."
)

try:
    from twilio.base.exceptions import TwilioRestException
    from twilio.rest import Client
except Exception:  # pragma: no cover
    TwilioRestException = Exception
    Client = None


OPT_OUT_KEYWORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "REVOKE", "OPTOUT"}
HELP_KEYWORDS = {"HELP", "INFO"}
OPT_IN_KEYWORDS = {"START", "UNSTOP", "YES"}
SMS_CUSTOMER_OPT_IN_TEMPLATE_VERSION = "customer_transactional_opt_in_v2"
HELP_RESPONSE = (
    "MyHomeBro alerts: project updates, payments, and customer-care messages only. "
    "Reply STOP to opt out or START to opt back in. Help: support@myhomebro.com"
)
STOP_RESPONSE = "MyHomeBro: You have been unsubscribed from SMS notifications. Reply START to opt back in."
START_RESPONSE = "MyHomeBro: SMS notifications are enabled. Reply STOP to opt out or HELP for help."


def normalize_phone_to_e164(value: str | None) -> str:
    raw = "".join(ch for ch in str(value or "").strip() if ch.isdigit() or ch == "+")
    if not raw:
        return ""
    if raw.startswith("+"):
        return raw
    digits_only = "".join(ch for ch in raw if ch.isdigit())
    if len(digits_only) == 10:
        return f"+1{digits_only}"
    if len(digits_only) == 11 and digits_only.startswith("1"):
        return f"+{digits_only}"
    return raw


def _twilio_ready() -> bool:
    return bool(
        getattr(settings, "TWILIO_ACCOUNT_SID", "")
        and getattr(settings, "TWILIO_AUTH_TOKEN", "")
        and (_messaging_service_sid() or _from_phone_number())
        and Client is not None
    )


def _twilio_client():
    sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
    token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
    return Client(sid, token)


def _messaging_service_sid() -> str:
    return (
        getattr(settings, "TWILIO_MESSAGING_SERVICE_SID", "")
        or ""
    ).strip()


def _from_phone_number() -> str:
    return (
        getattr(settings, "TWILIO_PHONE_NUMBER", "")
        or getattr(settings, "TWILIO_FROM_NUMBER", "") or ""
    ).strip()


def _twilio_send_kwargs(*, to: str, body: str) -> dict[str, str]:
    payload = {"to": to, "body": body}
    messaging_service_sid = _messaging_service_sid()
    if messaging_service_sid:
        payload["messaging_service_sid"] = messaging_service_sid
    else:
        payload["from_"] = _from_phone_number()
    return payload


def _activity_preview(body: str) -> str:
    text = str(body or "").strip()
    return text[:120]


def _sms_dedupe_cache_key(*, phone_number_e164: str, dedupe_key: str) -> str:
    raw = f"{phone_number_e164}|{dedupe_key}".strip()
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest() if raw else ""
    return f"mhb:sms_dedupe:{digest}" if digest else ""


def _resolve_related_context(related_object=None) -> dict[str, Any]:
    agreement = None
    milestone = None
    invoice = None
    contractor = None
    homeowner = None
    if isinstance(related_object, Invoice):
        invoice = related_object
        agreement = related_object.agreement
    elif isinstance(related_object, Milestone):
        milestone = related_object
        agreement = related_object.agreement
    elif isinstance(related_object, Agreement):
        agreement = related_object
    elif isinstance(related_object, Homeowner):
        homeowner = related_object
    elif isinstance(related_object, Contractor):
        contractor = related_object

    if agreement is not None:
        contractor = agreement.contractor
        homeowner = agreement.homeowner
    elif milestone is not None and agreement is None:
        agreement = milestone.agreement
        contractor = agreement.contractor if agreement is not None else contractor
        homeowner = agreement.homeowner if agreement is not None else homeowner

    if homeowner is not None and contractor is None:
        contractor = getattr(homeowner, "created_by", None)

    return {
        "agreement": agreement,
        "milestone": milestone,
        "invoice": invoice,
        "contractor": contractor,
        "homeowner": homeowner,
    }


def _log_sms_activity(
    *,
    event_type: str,
    title: str,
    summary: str,
    phone: str,
    contractor: Contractor | None,
    agreement: Agreement | None = None,
    milestone: Milestone | None = None,
    metadata: dict[str, Any] | None = None,
    navigation_target: str = "",
    dedupe_key: str = "",
):
    if (metadata or {}).get("category") == "website_request_staff":
        return  # The website service records a recipient-free audit event.

    from projects.services.activity_feed import create_activity_event

    create_activity_event(
        contractor=contractor,
        agreement=agreement,
        milestone=milestone,
        event_type=event_type,
        title=title,
        summary=summary,
        severity=(
            ContractorActivityEvent.Severity.WARNING
            if event_type in {"sms_blocked", "sms_help_requested"}
            else ContractorActivityEvent.Severity.CRITICAL
            if event_type == "sms_failed"
            else ContractorActivityEvent.Severity.SUCCESS
        ),
        related_label=phone,
        icon_hint="sms",
        navigation_target=navigation_target,
        metadata=metadata or {},
        dedupe_key=dedupe_key,
    )


def get_sms_consent(phone_number: str | None) -> SMSConsent | None:
    normalized = normalize_phone_to_e164(phone_number)
    if not normalized:
        return None
    consent = SMSConsent.objects.filter(phone_number_e164=normalized).select_related("contractor", "homeowner").first()
    if consent is not None:
        legacy = SMSConsentStatus.objects.filter(phone_number=normalized).first()
        if legacy is not None:
            if not legacy.is_subscribed and (not consent.opted_out or consent.can_send_sms):
                consent.can_send_sms = False
                consent.opted_out = True
                consent.opted_out_at = legacy.opted_out_at or consent.opted_out_at or timezone.now()
                consent.opted_out_source = SMSConsent.OPT_OUT_SOURCE_INBOUND_STOP
                consent.last_inbound_keyword = "STOP"
                consent.save(
                    update_fields=[
                        "can_send_sms",
                        "opted_out",
                        "opted_out_at",
                        "opted_out_source",
                        "last_inbound_keyword",
                        "updated_at",
                    ]
                )
            elif legacy.is_subscribed and consent.opted_out and legacy.opted_in_at and (not consent.opted_out_at or legacy.opted_in_at >= consent.opted_out_at):
                consent.can_send_sms = True
                consent.opted_out = False
                consent.opted_in_at = legacy.opted_in_at
                consent.opted_in_source = SMSConsent.OPT_IN_SOURCE_INBOUND_START
                consent.last_inbound_keyword = "START"
                consent.save(
                    update_fields=[
                        "can_send_sms",
                        "opted_out",
                        "opted_in_at",
                        "opted_in_source",
                        "last_inbound_keyword",
                        "updated_at",
                    ]
                )
        return consent
    legacy = SMSConsentStatus.objects.filter(phone_number=normalized).first()
    if legacy is None:
        return None
    return SMSConsent.objects.create(
        phone_number_e164=normalized,
        can_send_sms=bool(legacy.is_subscribed),
        opted_out=not bool(legacy.is_subscribed),
        opted_out_at=legacy.opted_out_at,
        opted_in_at=legacy.opted_in_at,
        opted_in_source=SMSConsent.OPT_IN_SOURCE_INBOUND_START if legacy.is_subscribed and legacy.opted_in_at else "",
        opted_out_source=SMSConsent.OPT_OUT_SOURCE_INBOUND_STOP if not legacy.is_subscribed else "",
        last_inbound_keyword="START" if legacy.last_keyword_type == SMSConsentStatus.KEYWORD_OPT_IN else "STOP" if legacy.last_keyword_type == SMSConsentStatus.KEYWORD_OPT_OUT else legacy.last_keyword_type,
    )


def _sync_legacy_sms_status(*, phone_number_e164: str, subscribed: bool, keyword_type: str, body: str = "") -> None:
    if not phone_number_e164:
        return
    legacy, _ = SMSConsentStatus.objects.get_or_create(phone_number=phone_number_e164)
    legacy.is_subscribed = bool(subscribed)
    legacy.last_keyword_type = keyword_type
    if body:
        legacy.last_inbound_body = body
    if subscribed:
        legacy.opted_in_at = timezone.now()
    else:
        legacy.opted_out_at = timezone.now()
    legacy.save()


def _customer_notification_preference(homeowner: Homeowner | None):
    email = str(getattr(homeowner, "email", "") or "").strip().lower()
    if not email:
        return None
    try:
        from projects.models_customer_portal import CustomerNotificationPreference

        return CustomerNotificationPreference.objects.filter(customer_email=email).first()
    except Exception:
        return None


def _preference_allows_sms(*, homeowner: Homeowner | None, category: str = "customer_care") -> tuple[bool, str]:
    preference = _customer_notification_preference(homeowner)
    if preference is None:
        return True, "no_preference_record"
    if getattr(preference, "frequency", "") == getattr(preference, "FREQUENCY_OFF", "off"):
        return False, "notifications_off"
    channels = preference.channel_preferences or {}
    if channels.get("sms_enabled") is False:
        return False, "sms_channel_disabled"
    categories = preference.category_preferences or {}
    mapped_category = {
        "agreement": "agreement_updates",
        "milestone": "milestone_updates",
        "invoice": "invoice_payment_updates",
        "payment": "invoice_payment_updates",
        "customer_care": "",
    }.get(category, category)
    if mapped_category and categories.get(mapped_category) is False:
        return False, "sms_category_disabled"
    return True, "preference_allows_sms"


def get_sms_status_payload(*, phone_number: str | None = None, contractor: Contractor | None = None, homeowner: Homeowner | None = None) -> dict[str, Any]:
    normalized = normalize_phone_to_e164(
        phone_number
        or getattr(homeowner, "phone_number", "")
        or getattr(contractor, "phone", "")
    )
    consent = get_sms_consent(normalized)
    if consent is None and homeowner is not None:
        consent = homeowner.sms_consents.order_by("-updated_at", "-id").first()
    if consent is None and contractor is not None:
        consent = contractor.sms_consents.order_by("-updated_at", "-id").first()
    related_contractor = contractor or getattr(homeowner, "created_by", None) or getattr(consent, "contractor", None)
    last_event = None
    if related_contractor is not None and normalized:
        last_event = (
            related_contractor.activity_events.filter(
                event_type__in=["sms_sent", "sms_blocked", "sms_opt_in", "sms_opt_out", "sms_help_requested", "sms_failed"],
                metadata__phone=normalized,
            )
            .order_by("-created_at", "-id")
            .first()
        )
    return {
        "phone_number_e164": normalized,
        "sms_enabled": bool(consent and consent.can_send_sms and not consent.opted_out),
        "sms_opted_out": bool(consent.opted_out) if consent else False,
        "can_send_sms": bool(consent.can_send_sms) if consent else False,
        "consent_on_file": bool(consent),
        "twilio_configured": bool(_twilio_ready()),
        "consent_text": consent.consent_text_snapshot if consent else SMS_OPT_IN_DISCLOSURE,
        "consent_source_page": consent.consent_source_page if consent else "",
        "quiet_hours": {
            "enabled": True,
            "start_hour": int(getattr(settings, "SMS_QUIET_HOURS_START", 21) or 21),
            "end_hour": int(getattr(settings, "SMS_QUIET_HOURS_END", 8) or 8),
            "notice": "Most SMS notifications pause overnight unless the update is urgent.",
        },
        "opted_in_at": consent.opted_in_at.isoformat() if consent and consent.opted_in_at else None,
        "opted_out_at": consent.opted_out_at.isoformat() if consent and consent.opted_out_at else None,
        "last_inbound_keyword": consent.last_inbound_keyword if consent else "",
        "last_sms_event": {
            "event_type": last_event.event_type,
            "created_at": last_event.created_at.isoformat() if last_event and last_event.created_at else None,
            "summary": last_event.summary if last_event else "",
        }
        if last_event
        else None,
    }


def set_sms_opt_in(
    *,
    phone_number: str,
    contractor: Contractor | None = None,
    homeowner: Homeowner | None = None,
    source: str = SMSConsent.OPT_IN_SOURCE_ADMIN,
    consent_text_snapshot: str = "",
    consent_source_page: str = "",
) -> SMSConsent:
    normalized = normalize_phone_to_e164(phone_number)
    if not normalized:
        raise ValueError("Valid phone number is required.")
    consent, _ = SMSConsent.objects.get_or_create(phone_number_e164=normalized)
    consent.contractor = contractor or consent.contractor or getattr(homeowner, "created_by", None)
    consent.homeowner = homeowner or consent.homeowner
    consent.can_send_sms = True
    consent.opted_out = False
    consent.opted_in_at = timezone.now()
    consent.opted_in_source = source
    consent.last_inbound_keyword = "START" if source == SMSConsent.OPT_IN_SOURCE_INBOUND_START else "YES" if source == SMSConsent.OPT_IN_SOURCE_ESTIMATE_DELIVERY else consent.last_inbound_keyword
    if consent_text_snapshot:
        consent.consent_text_snapshot = consent_text_snapshot
    if consent_source_page:
        consent.consent_source_page = consent_source_page
    consent.save()
    preference = _customer_notification_preference(consent.homeowner)
    if preference is not None:
        channels = dict(preference.channel_preferences or {})
        if channels.get("sms_enabled") is not True:
            channels["sms_enabled"] = True
            preference.channel_preferences = channels
            preference.save(update_fields=["channel_preferences", "updated_at"])
    _sync_legacy_sms_status(
        phone_number_e164=normalized,
        subscribed=True,
        keyword_type=SMSConsentStatus.KEYWORD_OPT_IN,
        body="START" if source == SMSConsent.OPT_IN_SOURCE_INBOUND_START else "",
    )
    related_contractor = consent.contractor or getattr(consent.homeowner, "created_by", None)
    _log_sms_activity(
        event_type="sms_opt_in",
        title="SMS opt-in recorded",
        summary="SMS notifications are enabled for this phone number.",
        phone=normalized,
        contractor=related_contractor,
        agreement=None,
        milestone=None,
        metadata={"phone": normalized, "source": source},
        dedupe_key=f"sms_opt_in:{normalized}:{consent.opted_in_at.isoformat() if consent.opted_in_at else ''}",
    )
    return consent


def set_sms_opt_out(
    *,
    phone_number: str,
    contractor: Contractor | None = None,
    homeowner: Homeowner | None = None,
    source: str = SMSConsent.OPT_OUT_SOURCE_API,
    keyword: str = "STOP",
) -> SMSConsent:
    normalized = normalize_phone_to_e164(phone_number)
    if not normalized:
        raise ValueError("Valid phone number is required.")
    consent, _ = SMSConsent.objects.get_or_create(phone_number_e164=normalized)
    consent.contractor = contractor or consent.contractor or getattr(homeowner, "created_by", None)
    consent.homeowner = homeowner or consent.homeowner
    consent.can_send_sms = False
    consent.opted_out = True
    consent.opted_out_at = timezone.now()
    consent.opted_out_source = source
    consent.last_inbound_keyword = keyword
    consent.save()
    _sync_legacy_sms_status(
        phone_number_e164=normalized,
        subscribed=False,
        keyword_type=SMSConsentStatus.KEYWORD_OPT_OUT,
        body=keyword,
    )
    related_contractor = consent.contractor or getattr(consent.homeowner, "created_by", None)
    _log_sms_activity(
        event_type="sms_opt_out",
        title="SMS opt-out recorded",
        summary="SMS notifications were disabled for this phone number.",
        phone=normalized,
        contractor=related_contractor,
        metadata={"phone": normalized, "source": source, "keyword": keyword},
        dedupe_key=f"sms_opt_out:{normalized}:{consent.opted_out_at.isoformat() if consent.opted_out_at else ''}",
    )
    return consent


def ensure_sms_consent(
    *,
    phone_number: str,
    contractor: Contractor | None = None,
    homeowner: Homeowner | None = None,
    source: str = SMSConsent.OPT_IN_SOURCE_AGREEMENT,
    consent_text_snapshot: str = "",
    consent_source_page: str = "",
) -> SMSConsent | None:
    normalized = normalize_phone_to_e164(phone_number)
    if not normalized:
        return None
    consent = get_sms_consent(normalized)
    if consent is None or consent.opted_out or not consent.can_send_sms:
        return set_sms_opt_in(
            phone_number=normalized,
            contractor=contractor,
            homeowner=homeowner,
            source=source,
            consent_text_snapshot=consent_text_snapshot,
            consent_source_page=consent_source_page,
        )
    updated_fields = []
    if contractor is not None and consent.contractor_id != getattr(contractor, "id", None):
        consent.contractor = contractor
        updated_fields.append("contractor")
    if homeowner is not None and consent.homeowner_id != getattr(homeowner, "id", None):
        consent.homeowner = homeowner
        updated_fields.append("homeowner")
    if updated_fields:
        consent.save(update_fields=updated_fields + ["updated_at"])
    return consent


def send_compliant_sms(
    to_phone,
    body,
    *,
    related_object=None,
    category="customer_care",
    dedupe_key: str = "",
) -> dict[str, Any]:
    text = str(body or "").strip()
    normalized_phone = normalize_phone_to_e164(to_phone)
    related = _resolve_related_context(related_object)
    contractor = related["contractor"]
    agreement = related["agreement"]
    milestone = related["milestone"]

    result = {
        "ok": False,
        "blocked": False,
        "status": "blocked",
        "reason_code": "",
        "detail": "",
        "phone_number_e164": normalized_phone,
        "twilio_sid": "",
        "category": category,
        "twilio_configured": bool(_twilio_ready()),
    }

    consent = get_sms_consent(normalized_phone)
    if not normalized_phone or not text:
        result["blocked"] = True
        result["reason_code"] = "invalid_input"
        result["detail"] = "Phone number and message body are required."
    elif dedupe_key:
        cache_key = _sms_dedupe_cache_key(phone_number_e164=normalized_phone, dedupe_key=dedupe_key)
        try:
            if cache_key and cache.get(cache_key):
                result["blocked"] = True
                result["status"] = "duplicate"
                result["reason_code"] = "duplicate_recent"
                result["detail"] = "Duplicate SMS suppressed."
        except Exception:
            pass
    if not result["blocked"] and consent is None:
        result["blocked"] = True
        result["reason_code"] = "no_consent"
        result["detail"] = "No SMS consent is on file for this phone number."
    elif not result["blocked"] and (consent.opted_out or not consent.can_send_sms):
        result["blocked"] = True
        result["reason_code"] = "opted_out"
        result["detail"] = "SMS cannot be sent because this phone number is opted out or not consented."
        contractor = contractor or consent.contractor or getattr(consent.homeowner, "created_by", None)
    elif not result["blocked"]:
        preference_allowed, preference_reason = _preference_allows_sms(
            homeowner=related.get("homeowner") or getattr(consent, "homeowner", None),
            category=category,
        )
        if not preference_allowed:
            result["blocked"] = True
            result["reason_code"] = preference_reason
            result["detail"] = "SMS cannot be sent because notification preferences do not allow SMS for this update."
            contractor = contractor or consent.contractor or getattr(consent.homeowner, "created_by", None)

    if result["blocked"]:
        _log_sms_activity(
            event_type="sms_blocked",
            title="SMS blocked",
            summary=result["detail"],
            phone=normalized_phone,
            contractor=contractor,
            agreement=agreement,
            milestone=milestone,
            metadata={
                "phone": normalized_phone,
                "message_preview": _activity_preview(text),
                "category": category,
                "dedupe_key": dedupe_key,
                "status": result["status"],
                "reason_code": result["reason_code"],
                "email_fallback_decision": "recommended",
                "email_fallback_reason": result["reason_code"],
            },
        )
        return result

    contractor = contractor or consent.contractor or getattr(consent.homeowner, "created_by", None)
    if not _twilio_ready():
        result["status"] = "failed"
        result["reason_code"] = "twilio_config_missing"
        result["detail"] = "Twilio Messaging Service is not configured."
        _log_sms_activity(
            event_type="sms_failed",
            title="SMS failed",
            summary=result["detail"],
            phone=normalized_phone,
            contractor=contractor,
            agreement=agreement,
            milestone=milestone,
            metadata={
                "phone": normalized_phone,
                "message_preview": _activity_preview(text),
                "category": category,
                "status": result["status"],
                "reason_code": result["reason_code"],
            },
        )
        return result

    try:
        message = _twilio_client().messages.create(**_twilio_send_kwargs(to=normalized_phone, body=text))
        sid = str(getattr(message, "sid", "") or "")
        result.update({"ok": True, "blocked": False, "status": "sent", "reason_code": "sent", "detail": "SMS queued.", "twilio_sid": sid})
        if dedupe_key:
            try:
                cache_key = _sms_dedupe_cache_key(phone_number_e164=normalized_phone, dedupe_key=dedupe_key)
                if cache_key:
                    cache.set(cache_key, True, timeout=60 * 60 * 24 * 365)
            except Exception:
                pass
        _log_sms_activity(
            event_type="sms_sent",
            title="SMS sent",
            summary="A compliant SMS notification was queued.",
            phone=normalized_phone,
            contractor=contractor,
            agreement=agreement,
            milestone=milestone,
            metadata={
                "phone": normalized_phone,
                "message_preview": _activity_preview(text),
                "twilio_sid": sid,
                "category": category,
                "delivery_status": str(getattr(message, "status", "") or ""),
                "dedupe_key": dedupe_key,
                "status": result["status"],
                "reason_code": result["reason_code"],
            },
            navigation_target=f"/app/agreements/{agreement.id}" if agreement is not None else "",
            dedupe_key=f"sms_sent:{sid}" if sid else "",
        )
        return result
    except TwilioRestException as exc:  # type: ignore[misc]
        error_code = str(getattr(exc, "code", "") or "")
        if error_code in {"21610", "30007"} and consent is not None:
            consent.can_send_sms = False
            consent.opted_out = True
            consent.opted_out_at = timezone.now()
            consent.opted_out_source = SMSConsent.OPT_OUT_SOURCE_TWILIO_ERROR
            consent.save(update_fields=["can_send_sms", "opted_out", "opted_out_at", "opted_out_source", "updated_at"])
        result.update({"status": "failed", "reason_code": "twilio_error", "detail": str(exc)})
    except Exception as exc:  # pragma: no cover
        result.update({"status": "failed", "reason_code": "twilio_error", "detail": str(exc)})

    _log_sms_activity(
        event_type="sms_failed",
        title="SMS failed",
        summary=result["detail"] or "Twilio rejected the SMS request.",
        phone=normalized_phone,
        contractor=contractor,
        agreement=agreement,
        milestone=milestone,
        metadata={
            "phone": normalized_phone,
            "message_preview": _activity_preview(text),
            "category": category,
            "twilio_sid": result["twilio_sid"],
            "dedupe_key": dedupe_key,
            "status": result["status"],
            "reason_code": result["reason_code"],
        },
    )
    return result


def send_sms_opt_in_request(*, phone_number: str, company_name: str, contractor: Contractor | None = None, dedupe_key: str = "") -> dict[str, Any]:
    """The sole pre-consent SMS exception: an explicit transactional opt-in request."""
    normalized = normalize_phone_to_e164(phone_number)
    consent = get_sms_consent(normalized)
    result = {"ok": False, "status": "failed", "reason_code": "", "detail": "", "twilio_sid": "", "phone_number_e164": normalized}
    if not normalized:
        result.update({"reason_code": "invalid_phone", "detail": "A valid mobile number is required."})
        return result
    if consent and consent.opted_out:
        result.update({"status": "opted_out", "reason_code": "opted_out", "detail": "Customer opted out of SMS."})
        return result
    if consent and consent.can_send_sms:
        result.update({"status": "already_consented", "reason_code": "already_consented", "detail": "SMS consent is already active."})
        return result
    if not _twilio_ready():
        result.update({"reason_code": "twilio_config_missing", "detail": "Text delivery is temporarily unavailable."})
        return result
    cache_key = _sms_dedupe_cache_key(phone_number_e164=normalized, dedupe_key=dedupe_key)
    try:
        if cache_key and cache.get(cache_key):
            result.update({"status": "duplicate", "reason_code": "duplicate_recent", "detail": "An opt-in request was recently sent."})
            return result
    except Exception:
        pass
    body = (
        f"MyHomeBro: {str(company_name or 'Your contractor')[:80]} would like to send you text messages with updates "
        "about agreements, invoices, payments, and project notifications. Do you consent to receive these messages "
        "from your contractor? Reply YES to consent. Message frequency varies. Msg & data rates may apply. "
        "Reply STOP to opt out or HELP for help."
    )
    try:
        message = _twilio_client().messages.create(**_twilio_send_kwargs(to=normalized, body=body))
        sid = str(getattr(message, "sid", "") or "")
        consent, _ = SMSConsent.objects.get_or_create(phone_number_e164=normalized)
        if contractor and not consent.contractor_id:
            consent.contractor = contractor
        if contractor and not consent.homeowner_id:
            consent.homeowner = Homeowner.objects.filter(
                created_by=contractor,
                phone_number__in={phone_number, normalized},
            ).order_by("-id").first()
        consent.consent_text_snapshot = f"{SMS_CUSTOMER_OPT_IN_TEMPLATE_VERSION}: {body}"
        consent.consent_source_page = "customer_transactional_sms"
        consent.save()
        if cache_key:
            cache.set(cache_key, True, timeout=60 * 60 * 24)
        result.update({"ok": True, "status": "consent_request_sent", "reason_code": "consent_pending", "detail": "Opt-in request sent.", "twilio_sid": sid})
        return result
    except Exception:
        result.update({"reason_code": "twilio_error", "detail": "Opt-in request could not be delivered."})
        return result


def send_contractor_opportunity_opt_in_request(
    *,
    phone_number: str,
    business_name: str,
    dedupe_key: str = "",
) -> dict[str, Any]:
    """Send the single permitted pre-consent invitation without project details."""
    normalized = normalize_phone_to_e164(phone_number)
    consent = get_sms_consent(normalized)
    result = {
        "ok": False,
        "status": "failed",
        "reason_code": "",
        "detail": "",
        "twilio_sid": "",
        "phone_number_e164": normalized,
    }
    if not normalized:
        result.update({"reason_code": "invalid_phone", "detail": "A valid mobile number is required."})
        return result
    if consent and consent.opted_out:
        result.update({"status": "opted_out", "reason_code": "opted_out", "detail": "This number opted out of SMS."})
        return result
    if consent and consent.can_send_sms:
        result.update({"status": "already_consented", "reason_code": "already_consented", "detail": "SMS consent is already active."})
        return result
    if not _twilio_ready():
        result.update({"reason_code": "twilio_config_missing", "detail": "Text delivery is temporarily unavailable."})
        return result
    cache_key = _sms_dedupe_cache_key(phone_number_e164=normalized, dedupe_key=dedupe_key)
    try:
        if cache_key and cache.get(cache_key):
            result.update({"status": "duplicate", "reason_code": "duplicate_recent", "detail": "An opt-in request was recently sent."})
            return result
    except Exception:
        pass
    business = str(business_name or "your business").strip()[:80]
    body = (
        f"MyHomeBro: A homeowner selected {business} for a project opportunity. "
        "Reply YES to receive the project details and messages from MyHomeBro. "
        "Msg frequency varies. Msg & data rates may apply. Reply STOP to opt out."
    )
    try:
        message = _twilio_client().messages.create(**_twilio_send_kwargs(to=normalized, body=body))
        sid = str(getattr(message, "sid", "") or "")
        consent, _ = SMSConsent.objects.get_or_create(phone_number_e164=normalized)
        consent.consent_text_snapshot = f"contractor_opportunity_opt_in_v1: {body}"
        consent.consent_source_page = "contractor_opportunity"
        consent.save(update_fields=["consent_text_snapshot", "consent_source_page", "updated_at"])
        if cache_key:
            cache.set(cache_key, True, timeout=60 * 60 * 24)
        result.update({
            "ok": True,
            "status": "consent_request_sent",
            "reason_code": "consent_pending",
            "detail": "Opt-in request sent.",
            "twilio_sid": sid,
        })
        return result
    except Exception:
        result.update({"reason_code": "twilio_error", "detail": "Opt-in request could not be delivered."})
        return result


def maybe_send_sms_for_activity_event(event) -> dict[str, Any] | None:
    trigger_map = {
        "payment_released": lambda e: f"Your payment for Agreement #{e.agreement_id} has been released.",
        "invoice_approved": lambda e: f"Your invoice for Agreement #{e.agreement_id} was approved.",
        "escrow_funded": lambda e: f"Escrow funding was received for Agreement #{e.agreement_id}.",
        "milestone_pending_approval": lambda e: f"A milestone was submitted for approval on Agreement #{e.agreement_id}.",
        "agreement_sent": lambda e: f"Agreement #{e.agreement_id} is ready for your review.",
    }
    builder = trigger_map.get(getattr(event, "event_type", ""))
    agreement = getattr(event, "agreement", None)
    if builder is None or agreement is None:
        return None
    homeowner = getattr(agreement, "homeowner", None)
    phone = normalize_phone_to_e164(getattr(homeowner, "phone_number", ""))
    if not phone:
        return None
    return send_compliant_sms(phone, builder(event), related_object=agreement, category="customer_care")


def handle_inbound_sms(*, from_phone: str, body: str, message_sid: str = "") -> dict[str, Any]:
    normalized_phone = normalize_phone_to_e164(from_phone)
    keyword = str(body or "").strip().upper()
    consent = get_sms_consent(normalized_phone)
    contractor = getattr(consent, "contractor", None) if consent else None
    homeowner = getattr(consent, "homeowner", None) if consent else None
    if keyword in OPT_OUT_KEYWORDS:
        set_sms_opt_out(
            phone_number=normalized_phone,
            contractor=contractor,
            homeowner=homeowner,
            source=SMSConsent.OPT_OUT_SOURCE_INBOUND_STOP,
            keyword=keyword,
        )
        from projects.services.proposal_customer_review import cancel_pending_estimate_sms
        cancel_pending_estimate_sms(normalized_phone)
        try:
            from projects.services.contractor_opportunities import mark_pending_opportunity_sms_opt_out
            mark_pending_opportunity_sms_opt_out(normalized_phone)
        except Exception:  # pragma: no cover - STOP acknowledgement must remain available
            logger.exception("Failed to mark pending contractor opportunity SMS opt-out for %s", normalized_phone)
        return {"message": STOP_RESPONSE, "keyword": "STOP", "phone_number_e164": normalized_phone}
    if keyword in OPT_IN_KEYWORDS:
        is_contractor_opportunity_opt_in = bool(
            consent and consent.consent_source_page == "contractor_opportunity"
        )
        set_sms_opt_in(
            phone_number=normalized_phone,
            contractor=contractor,
            homeowner=homeowner,
            source=(
                SMSConsent.OPT_IN_SOURCE_CONTRACTOR_OPPORTUNITY
                if is_contractor_opportunity_opt_in
                else SMSConsent.OPT_IN_SOURCE_ESTIMATE_DELIVERY
                if keyword == "YES"
                else SMSConsent.OPT_IN_SOURCE_INBOUND_START
            ),
            consent_text_snapshot=(consent.consent_text_snapshot if consent else ""),
            consent_source_page=(
                "contractor_opportunity"
                if is_contractor_opportunity_opt_in
                else (consent.consent_source_page if consent else "customer_transactional_sms")
                if keyword == "YES"
                else ""
            ),
        )
        from projects.services.proposal_customer_review import release_pending_estimate_sms
        release_pending_estimate_sms(normalized_phone, message_sid=message_sid)
        try:
            from projects.views.amendment_requests import release_pending_amendment_sms
            release_pending_amendment_sms(normalized_phone, message_sid=message_sid)
        except Exception:  # pragma: no cover - opt-in acknowledgement must remain available
            logger.exception("Failed to release pending amendment SMS for %s", normalized_phone)
        try:
            from projects.services.contractor_opportunities import release_pending_contractor_opportunity_sms
            release_pending_contractor_opportunity_sms(normalized_phone, message_sid=message_sid)
        except Exception:  # pragma: no cover - opt-in acknowledgement must remain available
            logger.exception("Failed to release pending contractor opportunity SMS for %s", normalized_phone)
        return {"message": START_RESPONSE, "keyword": "YES" if keyword == "YES" else "START", "phone_number_e164": normalized_phone}
    if keyword in HELP_KEYWORDS:
        if consent is not None:
            consent.last_inbound_keyword = keyword
            consent.save(update_fields=["last_inbound_keyword", "updated_at"])
        _log_sms_activity(
            event_type="sms_help_requested",
            title="SMS help requested",
            summary="The contact replied HELP and received the standard support guidance.",
            phone=normalized_phone,
            contractor=contractor or getattr(homeowner, "created_by", None),
            metadata={"phone": normalized_phone, "message_sid": message_sid},
            dedupe_key=f"sms_help_requested:{normalized_phone}:{message_sid or timezone.now().isoformat()}",
        )
        return {"message": HELP_RESPONSE, "keyword": "HELP", "phone_number_e164": normalized_phone}
    if consent is not None:
        consent.last_inbound_keyword = keyword
        consent.save(update_fields=["last_inbound_keyword", "updated_at"])
    return {"message": HELP_RESPONSE, "keyword": "DEFAULT", "phone_number_e164": normalized_phone}


def handle_sms_status_callback(*, message_sid: str, message_status: str, to_phone: str = "", error_code: str = "") -> dict[str, Any]:
    normalized_phone = normalize_phone_to_e164(to_phone)
    event = ContractorActivityEvent.objects.filter(
        event_type="sms_sent",
        metadata__twilio_sid=message_sid,
    ).order_by("-created_at", "-id").first()
    if event is not None:
        metadata = dict(event.metadata or {})
        metadata["delivery_status"] = message_status
        if error_code:
            metadata["error_code"] = error_code
        event.metadata = metadata
        event.save(update_fields=["metadata"])
    if message_status in {"failed", "undelivered"}:
        consent = get_sms_consent(normalized_phone)
        if consent is not None and error_code in {"21610", "30007"}:
            consent.can_send_sms = False
            consent.opted_out = True
            consent.opted_out_at = timezone.now()
            consent.opted_out_source = SMSConsent.OPT_OUT_SOURCE_TWILIO_ERROR
            consent.save(update_fields=["can_send_sms", "opted_out", "opted_out_at", "opted_out_source", "updated_at"])
        _log_sms_activity(
            event_type="sms_failed",
            title="SMS delivery failed",
            summary=f"Twilio reported {message_status} for the message delivery.",
            phone=normalized_phone,
            contractor=getattr(event, "contractor", None) if event else None,
            agreement=getattr(event, "agreement", None) if event else None,
            milestone=getattr(event, "milestone", None) if event else None,
            metadata={"phone": normalized_phone, "twilio_sid": message_sid, "delivery_status": message_status, "error_code": error_code},
            dedupe_key=f"sms_failed:{message_sid}:{message_status}",
        )
    return {"ok": True, "message_sid": message_sid, "message_status": message_status, "phone_number_e164": normalized_phone}
