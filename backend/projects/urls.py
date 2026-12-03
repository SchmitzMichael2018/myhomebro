from __future__ import annotations

from django.urls import path, include, re_path
from rest_framework.routers import DefaultRouter
from .views.website_service import WebsiteServiceProjectViewSet
from .website_draft_revisions import CLIENT_PREVIEW_ROUTE, client_draft_file
from .views.restaurant_menu import OwnerMenuView, OwnerMenuPublishView, OwnerMenuUnpublishView, OwnerMenuPhotoView, PublicMenuView, PublicMenuPhotoView
from rest_framework_nested.routers import NestedDefaultRouter

from .views.agreements import (
    AgreementViewSet,
    agreement_pdf,
    agreement_milestones,
    agreement_public_sign,
    agreement_public_pdf,
    send_final_agreement_link_view,
)
from .views.invoice import InvoiceViewSet, InvoicePDFView
from .views.invoice_direct_pay_email import invoice_email_direct_pay_link

from .views.milestone import (
    MilestoneViewSet,
    MilestoneFileViewSet,
    MilestoneCommentViewSet,
)
from .views.homeowner import HomeownerViewSet, customer_records
from .views.referrals import ReferralDashboardView
from .views.attribution import AttributionReportView, PublicAttributionEventView
from .views.project import ProjectViewSet
from .views.diy_planner import (
    DIYAIProposalApplyView,
    DIYAIProposalView,
    DIYAssetDetailView,
    DIYAssetView,
    DIYGetHelpView,
    DIYMeasurementListCreateView,
    DIYMeasurementDetailView,
    DIYPhaseDetailView,
    DIYPhaseListCreateView,
    DIYProjectDetailView,
    DIYProjectListCreateView,
    DIYProgressEntryView,
    DIYTaskDetailView,
    DIYTaskListCreateView,
)

from .views.dispute import (
    DisputeViewSet,
    public_dispute_detail,
    public_dispute_qualification,
    public_dispute_allocation_authorize,
    public_dispute_work_pause_respond,
    public_dispute_claim_access,
    public_dispute_external_document,
    public_dispute_message,
    public_dispute_accept,
    public_dispute_reject,
)

from .views.attachments import (
    AgreementAttachmentViewSet,
    AgreementAttachmentNestedView,
)

from .views.agreements_bulk_delete import BulkDeleteAgreementsView
from .views.agreements_merge import MergeAgreementsView
from .views.calendar import MilestoneCalendarView, AgreementCalendarView, EstimateAppointmentCalendarView
from .views.estimate_appointment_confirmation import (
    ContractorEstimateAppointmentConfirmationView,
    ContractorEstimateAppointmentIcsView,
    PublicEstimateAppointmentConfirmationView,
    PublicEstimateAppointmentIcsView,
)
from .views.contractors.public import ContractorPublicProfileView
from .views.notifications import (
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationUnreadCountView,
)
from .views.recommendations import RecommendationMeView
from .views.dispute_workorders import DisputeWorkOrderViewSet
from .views.support_tickets import SupportTicketViewSet

from .views.magic_invoice import (
    MagicInvoiceView,
    MagicInvoiceApproveView,
    MagicInvoiceDisputeView,
)
from .views.magic_invoice_pdf import MagicInvoicePDFView

from .views.public_intake import (
    PublicIntakeClarificationPhotoUploadView,
    PublicIntakeDescriptionImproveView,
    PublicIntakeView,
)
from .views.contractor_discovery import (
    AdminContractorDirectoryView,
    AdminContractorDirectoryClaimLinkView,
    AdminContractorDirectoryJoinInviteView,
    AdminContractorDirectoryArchiveView,
    AdminContractorDirectoryImportApplyView,
    AdminContractorDirectoryImportPreviewView,
    AdminContractorDirectoryManualClaimView,
    AdminContractorDirectoryOutreachLogView,
    AdminContractorDirectoryRestoreView,
    AdminContractorSearchCaptureView,
    AdminContractorSearchView,
    AdminContractorOpportunityListView,
    ContractorDirectoryClaimView,
    ContractorOpportunityAgreementDraftView,
    ContractorOpportunityDeclineView,
    ContractorOpportunityListView,
    ContractorOpportunityAcceptView,
    ContractorDiscoveryClaimView,
    PublicIntakeSelectContractorView,
    PublicIntakeContractorSearchView,
    PublicIntakeSendContractorInvitesView,
)
from .views.contractor_activation import (
    ContractorActivationSummaryDismissView,
    ContractorActivationSummaryView,
)
from .views.public_intake_start import PublicIntakeStartView
from .views.public_improvements import (
    PublicImprovementCategoryView,
    PublicImprovementDetailView,
    PublicImprovementLibraryView,
)
from .views.admin_improvements import (
    AdminImprovementAssistView,
    AdminImprovementDetailView,
    AdminImprovementListView,
    AdminImprovementPreviewView,
    AdminImprovementTransitionView,
)
from .views.project_intake import ProjectIntakeViewSet

from .views.contractor_me import ContractorDeactivateView, ContractorMeView
from .views.activity_feed import ContractorActivityEventStateView, ContractorActivityFeedView
from .views.contractor_bids import ContractorBidsView, OpportunityEstimateAppointmentCreateView, OpportunityEstimateAppointmentTransitionView
from .views.contractor_service_area_opportunities import ContractorServiceAreaOpportunitiesView
from .views.estimate_availability import (
    EstimateAvailabilityWindowDetailView,
    EstimateAvailabilityWindowListView,
)
from .views.public_estimate_availability import (
    PublicEstimateAppointmentRequestView,
    PublicEstimateAvailabilityView,
)
from .views.proposals import (
    ProposalAttachmentDetailView,
    ProposalAttachmentListCreateView,
    ProposalDetailView,
    ProposalDeleteDraftView,
    ProposalCancelView,
    ProposalAppointmentView,
    ProposalLineItemDetailView,
    ProposalLineItemListCreateView,
    ProposalPricingBenchmarkView,
    ProposalCustomerPreviewView,
    ProposalSendReviewView,
    ProposalMessageView,
    PublicProposalMessageView,
    PublicProposalReviewView,
    ProposalPortalActivationView,
    ProposalTemplatePricingApplyView,
    ProposalListCreateView,
    ProposalMeasurementDetailView,
    ProposalMeasurementListCreateView,
)
from .views.website_builder import (
    ContractorWebsiteAiAssistView,
    ContractorWebsitePageDetailView,
    ContractorWebsitePagesView,
    ContractorWebsitePauseView,
    ContractorWebsitePreviewView,
    ContractorWebsitePublishView,
    ContractorWebsiteView,
    PublicWebsiteIntakeView,
    PublicWebsiteView,
)
from .views.compliance import ContractorCompliancePreviewView
from .views.contractor_onboarding_setup import ContractorOnboardingSetupView
from .views.workspace_context import WorkspaceContextView
from .views.onboarding import (
    ContractorOnboardingDismissStripePromptView,
    ContractorOnboardingEventView,
    ContractorOnboardingView,
)
from .views.sms_compliance import (
    SMSAutomationPreviewView,
    SMSOptInView,
    SMSOptOutView,
    SMSStatusView,
    twilio_inbound_sms,
    twilio_sms_status,
)
from .views.subaccounts import ContractorSubAccountViewSet, WhoAmIView

from .views.funding import (
    SendFundingLinkView,
    PublicFundingInfoView,
    CreateFundingPaymentIntentView,
    AgreementFundingPreviewView,
    FundingReceiptView,
)

from .views_template import (
    TemplateGenerateMaterialsView,
)

from .views.template_views import (
    ApplyTemplateToAgreementView,
    ApplyTemplateToNewAgreementView,
    ResetAgreementStep1View,
    SaveAgreementAsTemplateView,
    TemplateDetailView,
    TemplateDiscoverView,
    TemplateSuggestPricingView,
    TemplateApplyPricingView,
    TemplateImproveDescriptionView,
    TemplateImproveMilestoneDescriptionsView,
    TemplateListCreateView,
    TemplateSuggestTypeSubtypeView,
    TemplateCreateFromScopeView,
    TemplateVisibilityUpdateView,
    UpdateSourceTemplateFromAgreementView,
)

from .views.agreements_amend import create_amendment
from .views.amendment_requests import ContractorAgreementAmendmentImproveView, ContractorAgreementAmendmentRequestView, ContractorAmendmentNotifyView, AmendmentRequestResponseView, ContractorAmendmentApplyView, AmendmentRequestViewedView
from .views.refund import AgreementRefundCompatView
from .views.refund_requests import ContractorAgreementRefundRequestView, ContractorRefundRequestResponseView

from .views.employee_assignments import (
    assign_agreement,
    unassign_agreement,
    assign_milestone,
    unassign_milestone,
)
from .views.employee_milestones import (
    my_milestones,
    milestone_detail,
    add_comment,
    update_or_delete_comment,
    upload_file,
    delete_file,
    mark_milestone_complete,
)

from .views.employee_profile import EmployeeMeProfileView
from .views.workforce import WorkforceAssignmentsView, WorkforceCatalogView
from .views.crew_recommendations import (
    CrewAssignmentDraftApplyView,
    CrewAssignmentDraftCreateView,
    CrewAssignmentDraftValidateApplyView,
    CrewRecommendationPreviewView,
)

from .views.employee_agreements import (
    my_agreements,
    agreement_detail as employee_agreement_detail,
)

from .views.assignments_conflicts import check_assignment_conflicts
from .views.assignment_status import (
    agreement_assignment_status,
    milestone_assignment_status,
)
from .views.assignment_calendar import AssignmentCalendarView
from .views.subaccount_schedule import (
    subaccount_schedule,
    add_schedule_exception,
    delete_schedule_exception,
)

from .views.business_dashboard import (
    BusinessDashboardDrilldownAPIView,
    BusinessDashboardCompletedJobsExportView,
    BusinessDashboardFeesExportView,
    BusinessDashboardPayoutsExportView,
    BusinessDashboardRevenueExportView,
    BusinessDashboardSummaryAPIView,
    ContractorInsightsGoalDetailAPIView,
    ContractorInsightsGoalsAPIView,
    ContractorInsightsPreferenceAPIView,
)
from .views.capture import (
    CaptureArchiveView,
    CaptureArtifactListView,
    CaptureApproveView,
    CaptureApplicationPreviewView,
    CaptureApplyView,
    CaptureDetailView,
    CaptureDuplicatesView,
    CaptureListCreateView,
    CaptureProcessView,
    CaptureReceiptView,
    CaptureReviewView,
    CaptureRetryView,
    CaptureSummaryView,
    CaptureTimelineView,
    CaptureProjectOptionsView,
    CustomerChangeIntakeStatusView,
    CustomerChangeIntakeView,
)
from .views.capture_conversational import (
    CaptureConversationalConfirmView,
    CaptureConversationalCancelView,
    CaptureConversationalContextSearchView,
    CaptureConversationalCompleteHandoffView,
    CaptureConversationalFollowUpView,
    CaptureConversationalRouteView,
    CaptureProfileListView,
)
from .views.capture_qr import (
    CaptureQrAssetActionView,
    CaptureQrAssetAnalyticsView,
    CaptureQrAssetDetailView,
    CaptureQrAssetListView,
    CaptureQrAssetQrView,
    PublicCaptureQrView,
)
from .views.measurement import ManualMeasurementPreviewView, MeasurementSessionDetailView
from .views.measurement_plan import (
    PlanAnnotationActionView,
    PlanAnnotationCreateView,
    PlanCalibrationCreateView,
    PlanCalibrationInvalidateView,
    PlanDocumentDetailView,
    PlanDocumentFileView,
    PlanDocumentListCreateView,
)
from .views.measurement_photo import (
    PhotoAnnotationActionView,
    PhotoAnnotationCreateView,
    PhotoCalibrationCreateView,
    PhotoCalibrationInvalidateView,
    PhotoDocumentDetailView,
    PhotoDocumentImageView,
    PhotoDocumentListCreateView,
)
from .views.takeoff import (
    MaterialLibraryDetailView,
    MaterialLibraryListCreateView,
    TakeoffActionView,
    TakeoffDetailView,
    TakeoffEstimatePreviewView,
    TakeoffListCreateView,
)
from .views.contractor_operations import ContractorOperationsDashboardView
from .views.expense_requests import ExpenseRequestViewSet
from .views.subcontractor_invitations import (
    AgreementSubcontractorInvitationsView,
    RevokeSubcontractorInvitationView,
    SubcontractorInvitationAcceptView,
)
from .views.subcontractor_work import (
    my_assigned_subcontractor_work,
    subcontractor_milestone_comments,
    subcontractor_milestone_detail,
    subcontractor_milestone_files,
    subcontractor_submit_completion,
    subcontractor_request_review,
)
from .views.subcontractor_milestone_agreements import (
    MilestoneSubcontractorAgreementView,
    SubcontractorMilestoneAgreementAcceptView,
    SubcontractorMilestoneAgreementDeclineView,
    SubcontractorMilestoneAgreementView,
)
from .views.subcontractor_quotes import SubcontractorQuoteRequestViewSet
from .views.subcontractor_hub import (
    AgreementSubcontractorAssignmentsView,
    ContractorSubcontractorAssignmentsView,
    ContractorSubcontractorDirectoryView,
    ContractorSubcontractorInvitationRevokeView,
    ContractorSubcontractorInvitationsView,
    ContractorSubcontractorInviteView,
    ContractorSubcontractorWorkReviewView,
    ContractorSubcontractorWorkSubmissionListView,
)
from .views.public_presence import (
    ContractorGalleryDetailView,
    ContractorGalleryListCreateView,
    ContractorPublicLeadAcceptView,
    ContractorPublicLeadAnalyzeView,
    ContractorPublicLeadCreateAgreementView,
    ContractorPublicLeadConvertHomeownerView,
    ContractorPublicLeadDetailView,
    ContractorPublicLeadListView,
    ContractorPublicLeadRejectView,
    ContractorPublicLeadSendIntakeView,
    ContractorPublicProfileGenerateView,
    ContractorPublicProfileManageView,
    ContractorPublicProfileQrView,
    ContractorReviewDetailView,
    ContractorReviewListCreateView,
    PublicContractorQuoteDescriptionImproveView,
    PublicContractorQuoteRequestView,
    PublicContractorGalleryView,
    PublicContractorIntakeView,
    PublicContractorProfileView as PublicContractorProfileBySlugView,
    PublicContractorQrView,
    PublicContractorReviewsView,
    PublicContractorRatingView,
)
from .views.subcontractor_payouts import (
    ExecuteMilestonePayoutView,
    ResetMilestonePayoutView,
    RetryMilestonePayoutView,
    ReleaseSubcontractorPaymentView,
    SubcontractorPayoutAccountManageView,
    SubcontractorPayoutAccountStartView,
    SubcontractorPayoutAccountStatusView,
)
from .views.payout_history import (
    ContractorPayoutDetailView,
    ContractorPayoutHistoryExportView,
    ContractorPayoutHistoryView,
)
from .views.contractor_payout_history import ContractorPayoutHistoryView as ContractorCompletedPayoutHistoryView
from .views.customer_portal import (
    AgreementMagicAccessView,
    AgreementMagicPdfView,
    CustomerPortalBidAcceptView,
    CustomerPortalAccountView,
    CustomerPortalAgreementAmendmentImproveView,
    CustomerPortalAgreementAmendmentRequestView,
    CustomerPortalAgreementDisputeView,
    CustomerPortalAgreementRefundRequestView,
    CustomerPortalRefundRequestResponseView,
    CustomerPortalCreatePasswordView,
    CustomerPortalDrawDisputeView,
    CustomerPortalNotificationArchiveView,
    CustomerPortalNotificationCleanupPreferenceView,
    CustomerPortalNotificationPreferenceView,
    CustomerPortalNotificationMarkAllReadView,
    CustomerPortalNotificationMarkReadView,
    CustomerPortalNotificationRestoreView,
    CustomerPortalProfileView,
    CustomerPortalRentalOperationsCheckoutView,
    CustomerPortalTeamMemberView,
    CustomerPortalVendorBusinessSearchView,
    CustomerPortalVendorContractorSearchView,
    CustomerPortalVendorImportView,
    CustomerPortalVendorView,
    CustomerPortalHomeSystemView,
    CustomerPortalHomeSystemReminderDetailView,
    CustomerPortalHomeSystemRecommendationPreferenceView,
    CustomerPortalHomeSystemServiceRequestView,
    CustomerPortalHomeSystemServiceView,
    CustomerPortalPropertyWorkOrderAgreementDraftView,
    CustomerPortalPropertyWorkOrderContractorMatchView,
    CustomerPortalPropertyWorkOrderMarketplaceView,
    CustomerPortalPropertyWorkOrderView,
    PropertyWorkOrderRecipientInvitationResponseView,
    CustomerPortalPropertyUnitBulkView,
    CustomerPortalPropertyUnitView,
    CustomerPortalPropertyProfileView,
    CustomerPortalSmartCaptureApproveView,
    CustomerPortalSmartCaptureCancelView,
    CustomerPortalSmartCaptureDetailView,
    CustomerPortalSmartCaptureRetryView,
    CustomerPortalSmartCaptureView,
    CustomerPortalTenantMaintenanceRequestView,
    CustomerPortalTenantView,
    CustomerPortalPropertyUploadView,
    TenantMaintenanceRequestPublicView,
    TenantMaintenanceRequestStatusView,
    TenantMaintenanceRequestVerifiedSubmitView,
    TenantMaintenanceRequestVerifyView,
    CustomerPortalUploadSessionDetailView,
    CustomerPortalUploadSessionView,
    CustomerPortalApplyDocumentExtractionView,
    CustomerPortalReimbursementApproveView,
    CustomerPortalReimbursementDenyView,
    CustomerPortalReviewSubmitView,
    CustomerPortalRequestCreateView,
    CustomerPortalRequestCancelView,
    CustomerPortalRequestContractorSelectView,
    CustomerPortalRequestDetailView,
    CustomerPortalRequestImproveView,
    CustomerPortalRequestMatchingView,
    CustomerProjectDashboardView,
    CustomerPortalRequestLinkView,
    CustomerPortalReferralDashboardView,
    CustomerPortalView,
)
from .views.milestone_workflow import (
    approve_work_submission,
    reviewer_queue,
    send_back_work_submission,
    submit_work_for_review,
)

from .views.agreement_closeout import (
    AgreementClosureStatusView,
    AgreementCloseAndArchiveView,
)
from .views.draw_requests import (
    AgreementDrawListCreateView,
    AgreementExternalPaymentListView,
    DrawApproveView,
    ContractorDrawRequestListView,
    DrawReleaseView,
    DrawRecordExternalPaymentView,
    DrawRejectView,
    DrawResendReviewEmailView,
    DrawRequestChangesView,
    DrawSubmitView,
)
from .views.magic_draw_request import (
    MagicDrawRequestApproveView,
    MagicDrawRequestChangesView,
    MagicDrawRequestView,
)
from .views.project_assistant_quick_capture import (
    ProjectAssistantQuickCaptureActionApproveView,
    ProjectAssistantQuickCaptureActionDetailView,
    ProjectAssistantQuickCaptureActionListView,
    ProjectAssistantQuickCaptureApproveView,
    ProjectAssistantQuickCaptureCancelView,
    ProjectAssistantQuickCaptureSessionDetailView,
    ProjectAssistantQuickCaptureSessionListView,
)
from .views.project_assistant_smart_capture import (
    ProjectAssistantSmartCaptureApproveView,
    ProjectAssistantSmartCaptureCancelView,
    ProjectAssistantSmartCaptureDetailView,
    ProjectAssistantSmartCaptureListView,
    ProjectAssistantSmartCaptureRetryView,
)

from .views.invoice_direct_pay import invoice_create_direct_pay_link

from projects.api.ai_agreement_views import (
    ai_agreement_description,
    ai_orchestrate_assistant,
    ai_classify_project,
    ai_suggest_milestones,
    ai_refresh_pricing_estimate,
    ai_draft_project,
    agreement_estimate_preview,
)

from .views_template_recommend import TemplateRecommendView
from .views.project_taxonomy import ProjectTypeViewSet, ProjectSubtypeViewSet
from .views.warranty import (
    AgreementWarrantyViewSet,
    CustomerWarrantyAcknowledgmentView,
    CustomerWarrantyEvidenceView,
    CustomerWarrantyRequestView,
    WarrantyDashboardView,
    WarrantyRequestViewSet,
)
from .views.maintenance_work_orders import MaintenanceWorkOrderViewSet

app_name = "projects_api"

router = DefaultRouter(trailing_slash="/?")
router.register(r"website-service-projects", WebsiteServiceProjectViewSet, basename="website-service-projects")
router.register(r"homeowners", HomeownerViewSet, basename="homeowners")
router.register(r"projects", ProjectViewSet, basename="projects")
router.register(r"agreements", AgreementViewSet, basename="agreements")
router.register(r"invoices", InvoiceViewSet, basename="invoices")
router.register(r"milestones", MilestoneViewSet, basename="milestones")
router.register(r"milestone-files", MilestoneFileViewSet, basename="milestone-files")
router.register(r"disputes", DisputeViewSet, basename="disputes")
router.register(r"expense-requests", ExpenseRequestViewSet, basename="expense-requests")
router.register(r"attachments", AgreementAttachmentViewSet, basename="attachments")
router.register(r"subaccounts", ContractorSubAccountViewSet, basename="subaccounts")
router.register(r"dispute-workorders", DisputeWorkOrderViewSet, basename="dispute-workorders")
router.register(r"project-types", ProjectTypeViewSet, basename="project-types")
router.register(r"project-subtypes", ProjectSubtypeViewSet, basename="project-subtypes")
router.register(r"warranties", AgreementWarrantyViewSet, basename="warranties")
router.register(r"warranty-requests", WarrantyRequestViewSet, basename="warranty-requests")
router.register(r"intakes", ProjectIntakeViewSet, basename="project-intakes")
router.register(r"support-tickets", SupportTicketViewSet, basename="support-tickets")
router.register(r"subcontractor-quotes", SubcontractorQuoteRequestViewSet, basename="subcontractor-quotes")
router.register(r"maintenance-work-orders", MaintenanceWorkOrderViewSet, basename="maintenance-work-orders")

milestone_router = NestedDefaultRouter(
    router, r"milestones", lookup="milestone", trailing_slash="/?"
)
milestone_router.register(
    r"comments", MilestoneCommentViewSet, basename="milestone-comments"
)

agreements_router = NestedDefaultRouter(
    router, r"agreements", lookup="agreement", trailing_slash="/?"
)
agreements_router.register(
    r"attachments",
    AgreementAttachmentNestedView,
    basename="agreement-attachments",
)

urlpatterns = [
    path("admin/improvements/", AdminImprovementListView.as_view(), name="admin-improvement-list"),
    path("admin/improvements/assist/", AdminImprovementAssistView.as_view(), name="admin-improvement-assist"),
    path("admin/improvements/preview/<slug:public_slug>/", AdminImprovementPreviewView.as_view(), name="admin-improvement-preview"),
    path("admin/improvements/<int:article_id>/", AdminImprovementDetailView.as_view(), name="admin-improvement-detail"),
    path("admin/improvements/<int:article_id>/<str:action>/", AdminImprovementTransitionView.as_view(), name="admin-improvement-transition"),
    path("public/improvements/", PublicImprovementLibraryView.as_view(), name="public-improvement-library"),
    path("public/improvements/<slug:category_slug>/", PublicImprovementCategoryView.as_view(), name="public-improvement-category"),
    path("public/improvements/<slug:category_slug>/<slug:improvement_slug>/", PublicImprovementDetailView.as_view(), name="public-improvement-detail"),
    path("attribution/track/", PublicAttributionEventView.as_view(), name="attribution-track"),
    path("attribution/report/", AttributionReportView.as_view(), name="attribution-report"),
    path("referrals/dashboard/", ReferralDashboardView.as_view(), name="referral-dashboard"),
    path("customer-portal/<str:token>/diy-projects/", DIYProjectListCreateView.as_view(), name="customer-diy-projects"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/", DIYProjectDetailView.as_view(), name="customer-diy-project-detail"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/phases/", DIYPhaseListCreateView.as_view(), name="customer-diy-phase-create"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/phases/<int:phase_id>/", DIYPhaseDetailView.as_view(), name="customer-diy-phase-detail"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/phases/<int:phase_id>/tasks/", DIYTaskListCreateView.as_view(), name="customer-diy-task-create"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/tasks/<int:task_id>/", DIYTaskDetailView.as_view(), name="customer-diy-task-detail"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/measurements/", DIYMeasurementListCreateView.as_view(), name="customer-diy-measurement-create"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/measurements/<int:measurement_id>/", DIYMeasurementDetailView.as_view(), name="customer-diy-measurement-detail"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/progress/", DIYProgressEntryView.as_view(), name="customer-diy-progress-create"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/assets/", DIYAssetView.as_view(), name="customer-diy-asset-create"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/assets/<int:asset_id>/", DIYAssetDetailView.as_view(), name="customer-diy-asset-detail"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/assistant/proposals/", DIYAIProposalView.as_view(), name="customer-diy-ai-proposal"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/assistant/proposals/<uuid:proposal_id>/apply/", DIYAIProposalApplyView.as_view(), name="customer-diy-ai-apply"),
    path("customer-portal/<str:token>/diy-projects/<uuid:project_id>/get-help/", DIYGetHelpView.as_view(), name="customer-diy-get-help"),
    path("captures/", CaptureListCreateView.as_view(), name="capture-list-create"),
    path("captures/summary/", CaptureSummaryView.as_view(), name="capture-summary"),
    path("captures/project-options/", CaptureProjectOptionsView.as_view(), name="capture-project-options"),
    path("captures/profiles/", CaptureProfileListView.as_view(), name="capture-profile-list"),
    path("captures/conversational/route/", CaptureConversationalRouteView.as_view(), name="capture-conversational-route"),
    path("captures/conversational/follow-up/", CaptureConversationalFollowUpView.as_view(), name="capture-conversational-follow-up"),
    path("captures/conversational/confirm/", CaptureConversationalConfirmView.as_view(), name="capture-conversational-confirm"),
    path("captures/conversational/cancel/", CaptureConversationalCancelView.as_view(), name="capture-conversational-cancel"),
    path("captures/conversational/contexts/", CaptureConversationalContextSearchView.as_view(), name="capture-conversational-contexts"),
    path("captures/conversational/complete-handoff/", CaptureConversationalCompleteHandoffView.as_view(), name="capture-conversational-complete-handoff"),
    path("captures/customer-change-intake/", CustomerChangeIntakeView.as_view(), name="customer-change-intake"),
    path("captures/customer-change-intake/<uuid:capture_id>/", CustomerChangeIntakeStatusView.as_view(), name="customer-change-intake-status"),
    path("captures/<uuid:capture_id>/", CaptureDetailView.as_view(), name="capture-detail"),
    path("captures/<uuid:capture_id>/timeline/", CaptureTimelineView.as_view(), name="capture-timeline"),
    path("captures/<uuid:capture_id>/artifacts/", CaptureArtifactListView.as_view(), name="capture-artifacts"),
    path("captures/<uuid:capture_id>/archive/", CaptureArchiveView.as_view(), name="capture-archive"),
    path("captures/<uuid:capture_id>/process/", CaptureProcessView.as_view(), name="capture-process"),
    path("captures/<uuid:capture_id>/retry/", CaptureRetryView.as_view(), name="capture-retry"),
    path("captures/<uuid:capture_id>/review/", CaptureReviewView.as_view(), name="capture-review"),
    path("captures/<uuid:capture_id>/approve/", CaptureApproveView.as_view(), name="capture-approve"),
    path("captures/<uuid:capture_id>/application-preview/", CaptureApplicationPreviewView.as_view(), name="capture-application-preview"),
    path("captures/<uuid:capture_id>/apply/", CaptureApplyView.as_view(), name="capture-apply"),
    path("captures/<uuid:capture_id>/duplicates/", CaptureDuplicatesView.as_view(), name="capture-duplicates"),
    path("captures/<uuid:capture_id>/receipt/", CaptureReceiptView.as_view(), name="capture-receipt"),
    path("measurements/manual-preview/", ManualMeasurementPreviewView.as_view(), name="measurement-manual-preview"),
    path("measurements/<int:session_id>/", MeasurementSessionDetailView.as_view(), name="measurement-session-detail"),
    path("measurement-plan-documents/", PlanDocumentListCreateView.as_view(), name="measurement-plan-document-list"),
    path("measurement-plan-documents/<int:document_id>/", PlanDocumentDetailView.as_view(), name="measurement-plan-document-detail"),
    path("measurement-plan-documents/<int:document_id>/file/", PlanDocumentFileView.as_view(), name="measurement-plan-document-file"),
    path("measurement-plan-documents/<int:document_id>/calibrations/", PlanCalibrationCreateView.as_view(), name="measurement-plan-calibration-create"),
    path("measurement-plan-calibrations/<int:calibration_id>/invalidate/", PlanCalibrationInvalidateView.as_view(), name="measurement-plan-calibration-invalidate"),
    path("measurement-plan-documents/<int:document_id>/annotations/", PlanAnnotationCreateView.as_view(), name="measurement-plan-annotation-create"),
    path("measurement-plan-annotations/<int:annotation_id>/<str:action>/", PlanAnnotationActionView.as_view(), name="measurement-plan-annotation-action"),
    path("measurement-photo-documents/", PhotoDocumentListCreateView.as_view(), name="measurement-photo-document-list"),
    path("measurement-photo-documents/<int:document_id>/", PhotoDocumentDetailView.as_view(), name="measurement-photo-document-detail"),
    path("measurement-photo-documents/<int:document_id>/image/", PhotoDocumentImageView.as_view(), name="measurement-photo-document-image"),
    path("measurement-photo-documents/<int:document_id>/calibrations/", PhotoCalibrationCreateView.as_view(), name="measurement-photo-calibration-create"),
    path("measurement-photo-calibrations/<int:calibration_id>/invalidate/", PhotoCalibrationInvalidateView.as_view(), name="measurement-photo-calibration-invalidate"),
    path("measurement-photo-documents/<int:document_id>/annotations/", PhotoAnnotationCreateView.as_view(), name="measurement-photo-annotation-create"),
    path("measurement-photo-annotations/<int:annotation_id>/<str:action>/", PhotoAnnotationActionView.as_view(), name="measurement-photo-annotation-action"),
    path("materials/", MaterialLibraryListCreateView.as_view(), name="material-library"),
    path("materials/<int:material_id>/", MaterialLibraryDetailView.as_view(), name="material-library-detail"),
    path("takeoffs/", TakeoffListCreateView.as_view(), name="takeoff-list-create"),
    path("takeoffs/<int:session_id>/", TakeoffDetailView.as_view(), name="takeoff-detail"),
    path("takeoffs/<int:session_id>/estimate-preview/", TakeoffEstimatePreviewView.as_view(), name="takeoff-estimate-preview"),
    path("takeoffs/<int:session_id>/<str:action>/", TakeoffActionView.as_view(), name="takeoff-action"),
    path("capture-qr-assets/", CaptureQrAssetListView.as_view(), name="capture-qr-assets"),
    path("capture-qr-assets/<uuid:asset_id>/", CaptureQrAssetDetailView.as_view(), name="capture-qr-asset"),
    path("capture-qr-assets/<uuid:asset_id>/qr/", CaptureQrAssetQrView.as_view(), name="capture-qr-image"),
    path("capture-qr-assets/<uuid:asset_id>/analytics/", CaptureQrAssetAnalyticsView.as_view(), name="capture-qr-analytics"),
    path("capture-qr-assets/<uuid:asset_id>/<str:action>/", CaptureQrAssetActionView.as_view(), name="capture-qr-action"),
    path("public/capture-qr/<str:token>/", PublicCaptureQrView.as_view(), name="public-capture-qr"),
    path("activity-feed/", ContractorActivityFeedView.as_view(), name="activity-feed"),
    path("activity-feed/<int:event_id>/<str:action>/", ContractorActivityEventStateView.as_view(), name="activity-event-state"),
    path("warranty/dashboard/", WarrantyDashboardView.as_view(), name="warranty-dashboard"),
    path("customer-portal/<str:token>/warranty-requests/", CustomerWarrantyRequestView.as_view(), name="customer-portal-warranty-requests"),
    path("customer-portal/<str:token>/warranty-requests/<int:request_id>/evidence/", CustomerWarrantyEvidenceView.as_view(), name="customer-portal-warranty-request-evidence"),
    path("customer-portal/<str:token>/warranty-requests/<int:request_id>/acknowledge/", CustomerWarrantyAcknowledgmentView.as_view(), name="customer-portal-warranty-request-acknowledge"),
    path("customers/records/", customer_records, name="customer-records"),
    path("contractor/website/", ContractorWebsiteView.as_view(), name="contractor-website"),
    path("contractor/website/ai-assist/", ContractorWebsiteAiAssistView.as_view(), name="contractor-website-ai-assist"),
    path("contractor/website/preview/", ContractorWebsitePreviewView.as_view(), name="contractor-website-preview"),
    path("contractor/website/publish/", ContractorWebsitePublishView.as_view(), name="contractor-website-publish"),
    path("contractor/website/pause/", ContractorWebsitePauseView.as_view(), name="contractor-website-pause"),
    path("contractor/website/pages/", ContractorWebsitePagesView.as_view(), name="contractor-website-pages"),
    path("contractor/website/pages/<int:page_id>/", ContractorWebsitePageDetailView.as_view(), name="contractor-website-page-detail"),
    path("project-assistant/quick-capture/sessions/", ProjectAssistantQuickCaptureSessionListView.as_view(), name="project-assistant-quick-capture-sessions"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/", ProjectAssistantQuickCaptureSessionDetailView.as_view(), name="project-assistant-quick-capture-session-detail"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/approve/", ProjectAssistantQuickCaptureApproveView.as_view(), name="project-assistant-quick-capture-approve"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/cancel/", ProjectAssistantQuickCaptureCancelView.as_view(), name="project-assistant-quick-capture-cancel"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/actions/", ProjectAssistantQuickCaptureActionListView.as_view(), name="project-assistant-quick-capture-actions"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/actions/<uuid:action_id>/", ProjectAssistantQuickCaptureActionDetailView.as_view(), name="project-assistant-quick-capture-action-detail"),
    path("project-assistant/quick-capture/sessions/<uuid:session_id>/actions/<uuid:action_id>/approve/", ProjectAssistantQuickCaptureActionApproveView.as_view(), name="project-assistant-quick-capture-action-approve"),
    path("project-assistant/smart-capture/sessions/", ProjectAssistantSmartCaptureListView.as_view(), name="project-assistant-smart-capture-sessions"),
    path("project-assistant/smart-capture/sessions/<uuid:session_id>/", ProjectAssistantSmartCaptureDetailView.as_view(), name="project-assistant-smart-capture-session-detail"),
    path("project-assistant/smart-capture/sessions/<uuid:session_id>/retry/", ProjectAssistantSmartCaptureRetryView.as_view(), name="project-assistant-smart-capture-retry"),
    path("project-assistant/smart-capture/sessions/<uuid:session_id>/approve/", ProjectAssistantSmartCaptureApproveView.as_view(), name="project-assistant-smart-capture-approve"),
    path("project-assistant/smart-capture/sessions/<uuid:session_id>/cancel/", ProjectAssistantSmartCaptureCancelView.as_view(), name="project-assistant-smart-capture-cancel"),
    path("recommendations/me/", RecommendationMeView.as_view(), name="recommendations-me"),
    path("twilio/inbound-sms/", twilio_inbound_sms, name="twilio-inbound-sms"),
    path("twilio/status/", twilio_sms_status, name="twilio-sms-status"),
    path("customer-portal/request-link/", CustomerPortalRequestLinkView.as_view(), name="customer-portal-request-link"),
    path("customer-portal/account/", CustomerPortalAccountView.as_view(), name="customer-portal-account"),
    path("customer-portal/<str:token>/create-password/", CustomerPortalCreatePasswordView.as_view(), name="customer-portal-create-password"),
    path("customer-portal/<str:token>/referrals/", CustomerPortalReferralDashboardView.as_view(), name="customer-portal-referrals"),
    path("customer-portal/<str:token>/", CustomerPortalView.as_view(), name="customer-portal-detail"),
    path("customer-portal/<str:token>/rental-operations/checkout/", CustomerPortalRentalOperationsCheckoutView.as_view(), name="customer-portal-rental-operations-checkout"),
    path("customer-portal/<str:token>/profile/", CustomerPortalProfileView.as_view(), name="customer-portal-profile"),
    path("customer-portal/<str:token>/team-members/", CustomerPortalTeamMemberView.as_view(), name="customer-portal-team-members"),
    path("customer-portal/<str:token>/team-members/<int:member_id>/", CustomerPortalTeamMemberView.as_view(), name="customer-portal-team-member-detail"),
    path("customer-portal/<str:token>/vendor-search/contractors/", CustomerPortalVendorContractorSearchView.as_view(), name="customer-portal-vendor-search-contractors"),
    path("customer-portal/<str:token>/vendor-search/businesses/", CustomerPortalVendorBusinessSearchView.as_view(), name="customer-portal-vendor-search-businesses"),
    path("customer-portal/<str:token>/vendors/", CustomerPortalVendorView.as_view(), name="customer-portal-vendors"),
    path("customer-portal/<str:token>/vendors/import/", CustomerPortalVendorImportView.as_view(), name="customer-portal-vendor-import"),
    path("customer-portal/<str:token>/vendors/<int:vendor_id>/", CustomerPortalVendorView.as_view(), name="customer-portal-vendor-detail"),
    path("customer-portal/<str:token>/smart-capture/sessions/", CustomerPortalSmartCaptureView.as_view(), name="customer-portal-smart-capture-sessions"),
    path("customer-portal/<str:token>/smart-capture/sessions/<uuid:session_id>/", CustomerPortalSmartCaptureDetailView.as_view(), name="customer-portal-smart-capture-detail"),
    path("customer-portal/<str:token>/smart-capture/sessions/<uuid:session_id>/retry/", CustomerPortalSmartCaptureRetryView.as_view(), name="customer-portal-smart-capture-retry"),
    path("customer-portal/<str:token>/smart-capture/sessions/<uuid:session_id>/approve/", CustomerPortalSmartCaptureApproveView.as_view(), name="customer-portal-smart-capture-approve"),
    path("customer-portal/<str:token>/smart-capture/sessions/<uuid:session_id>/cancel/", CustomerPortalSmartCaptureCancelView.as_view(), name="customer-portal-smart-capture-cancel"),
    path("customer-portal/<str:token>/properties/<int:property_id>/units/", CustomerPortalPropertyUnitView.as_view(), name="customer-portal-property-units"),
    path("customer-portal/<str:token>/properties/<int:property_id>/units/bulk/", CustomerPortalPropertyUnitBulkView.as_view(), name="customer-portal-property-units-bulk"),
    path("customer-portal/<str:token>/properties/<int:property_id>/units/<int:unit_id>/", CustomerPortalPropertyUnitView.as_view(), name="customer-portal-property-unit-detail"),
    path("customer-portal/<str:token>/properties/<int:property_id>/tenants/", CustomerPortalTenantView.as_view(), name="customer-portal-property-tenants"),
    path("customer-portal/<str:token>/properties/<int:property_id>/tenants/<int:tenancy_id>/", CustomerPortalTenantView.as_view(), name="customer-portal-property-tenant-detail"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/", CustomerPortalPropertyWorkOrderView.as_view(), name="customer-portal-property-work-orders"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/<int:work_order_id>/", CustomerPortalPropertyWorkOrderView.as_view(), name="customer-portal-property-work-order-detail"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/<int:work_order_id>/contractor-matches/", CustomerPortalPropertyWorkOrderContractorMatchView.as_view(), name="customer-portal-property-work-order-contractor-matches"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/<int:work_order_id>/send-to-marketplace/", CustomerPortalPropertyWorkOrderMarketplaceView.as_view(action="send"), name="customer-portal-property-work-order-send-marketplace"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/<int:work_order_id>/withdraw-marketplace/", CustomerPortalPropertyWorkOrderMarketplaceView.as_view(action="withdraw"), name="customer-portal-property-work-order-withdraw-marketplace"),
    path("customer-portal/<str:token>/properties/<int:property_id>/work-orders/<int:work_order_id>/create-agreement-draft/", CustomerPortalPropertyWorkOrderAgreementDraftView.as_view(), name="customer-portal-property-work-order-create-agreement-draft"),
    path("customer-portal/<str:token>/properties/<int:property_id>/tenant-maintenance-requests/", CustomerPortalTenantMaintenanceRequestView.as_view(), name="customer-portal-tenant-maintenance-requests"),
    path("customer-portal/<str:token>/properties/<int:property_id>/tenant-maintenance-requests/<int:request_id>/", CustomerPortalTenantMaintenanceRequestView.as_view(), name="customer-portal-tenant-maintenance-request-detail"),
    path("customer-portal/<str:token>/properties/<int:property_id>/tenant-maintenance-requests/<int:request_id>/create-work-order/", CustomerPortalTenantMaintenanceRequestView.as_view(), name="customer-portal-tenant-maintenance-request-create-work-order"),
    path("maintenance-request/verify/", TenantMaintenanceRequestVerifyView.as_view(), name="tenant-maintenance-request-verify"),
    path("maintenance-request/verified-submit/", TenantMaintenanceRequestVerifiedSubmitView.as_view(), name="tenant-maintenance-request-verified-submit"),
    path("maintenance-request/status/<uuid:token>/", TenantMaintenanceRequestStatusView.as_view(), name="tenant-maintenance-request-status"),
    path("maintenance-request/<str:token>/", TenantMaintenanceRequestPublicView.as_view(), name="tenant-maintenance-request-public"),
    path("work-order-invitations/<uuid:token>/<str:action>/", PropertyWorkOrderRecipientInvitationResponseView.as_view(), name="property-work-order-recipient-invitation-response"),
    path("customer-portal/<str:token>/requests/", CustomerPortalRequestCreateView.as_view(), name="customer-portal-request-create"),
    path("customer-portal/<str:token>/requests/<int:request_id>/", CustomerPortalRequestDetailView.as_view(), name="customer-portal-request-detail"),
    path("customer-portal/<str:token>/requests/<int:request_id>/cancel/", CustomerPortalRequestCancelView.as_view(), name="customer-portal-request-cancel"),
    path("customer-portal/<str:token>/requests/<int:request_id>/contractor-search/", CustomerPortalRequestMatchingView.as_view(), name="customer-portal-request-contractor-search"),
    path("customer-portal/<str:token>/requests/<int:request_id>/contractors/select/", CustomerPortalRequestContractorSelectView.as_view(), name="customer-portal-request-contractor-select"),
    path("customer-portal/<str:token>/requests/improve/", CustomerPortalRequestImproveView.as_view(), name="customer-portal-request-improve"),
    path("customer-portal/<str:token>/property/", CustomerPortalPropertyProfileView.as_view(), name="customer-portal-property"),
    path("customer-portal/<str:token>/property/systems/", CustomerPortalHomeSystemView.as_view(), name="customer-portal-home-system-create"),
    path("customer-portal/<str:token>/property/systems/<int:system_id>/", CustomerPortalHomeSystemView.as_view(), name="customer-portal-home-system-detail"),
    path("customer-portal/<str:token>/property/systems/<int:system_id>/reminder/", CustomerPortalHomeSystemReminderDetailView.as_view(), name="customer-portal-home-system-reminder-detail"),
    path("customer-portal/<str:token>/property/systems/<int:system_id>/mark-serviced/", CustomerPortalHomeSystemServiceView.as_view(), name="customer-portal-home-system-mark-serviced"),
    path("customer-portal/<str:token>/property/systems/<int:system_id>/service-request/", CustomerPortalHomeSystemServiceRequestView.as_view(), name="customer-portal-home-system-service-request"),
    path(
        "customer-portal/<str:token>/property/systems/recommendations/<str:recommendation_key>/<str:action>/",
        CustomerPortalHomeSystemRecommendationPreferenceView.as_view(),
        name="customer-portal-home-system-recommendation-preference",
    ),
    path(
        "customer-portal/<str:token>/property/upload-sessions/",
        CustomerPortalUploadSessionView.as_view(),
        name="customer-portal-upload-session-create",
    ),
    path(
        "customer-portal/<str:token>/property/<str:upload_kind>/",
        CustomerPortalPropertyUploadView.as_view(),
        name="customer-portal-property-upload",
    ),
    path(
        "customer-portal/upload-sessions/<str:session_token>/",
        CustomerPortalUploadSessionDetailView.as_view(),
        name="customer-portal-upload-session-detail",
    ),
    path(
        "customer-portal/<str:token>/property/documents/<int:document_id>/apply-extraction/",
        CustomerPortalApplyDocumentExtractionView.as_view(),
        name="customer-portal-document-apply-extraction",
    ),
    path(
        "customer-portal/<str:token>/notifications/<int:notification_id>/read/",
        CustomerPortalNotificationMarkReadView.as_view(),
        name="customer-portal-notification-read",
    ),
    path(
        "customer-portal/<str:token>/notifications/mark-all-read/",
        CustomerPortalNotificationMarkAllReadView.as_view(),
        name="customer-portal-notification-mark-all-read",
    ),
    path(
        "customer-portal/<str:token>/notifications/<int:notification_id>/archive/",
        CustomerPortalNotificationArchiveView.as_view(),
        name="customer-portal-notification-archive",
    ),
    path(
        "customer-portal/<str:token>/notifications/<int:notification_id>/restore/",
        CustomerPortalNotificationRestoreView.as_view(),
        name="customer-portal-notification-restore",
    ),
    path(
        "customer-portal/<str:token>/notifications/cleanup-preferences/",
        CustomerPortalNotificationCleanupPreferenceView.as_view(),
        name="customer-portal-notification-cleanup-preferences",
    ),
    path(
        "customer-portal/<str:token>/notifications/preferences/",
        CustomerPortalNotificationPreferenceView.as_view(),
        name="customer-portal-notification-preferences",
    ),
    path("customer-portal/<str:token>/bids/<str:bid_key>/accept/", CustomerPortalBidAcceptView.as_view(), name="customer-portal-bid-accept"),
    path("customer-portal/<str:token>/draws/<int:draw_id>/dispute/", CustomerPortalDrawDisputeView.as_view(), name="customer-portal-draw-dispute"),
    path("customer-portal/<str:token>/agreements/<int:agreement_id>/amendments/improve/", CustomerPortalAgreementAmendmentImproveView.as_view(), name="customer-portal-agreement-amendment-improve"),
    path("customer-portal/<str:token>/agreements/<int:agreement_id>/amendments/", CustomerPortalAgreementAmendmentRequestView.as_view(), name="customer-portal-agreement-amendment-request"),
    path("customer-portal/<str:token>/agreements/<int:agreement_id>/refunds/", CustomerPortalAgreementRefundRequestView.as_view(), name="customer-portal-agreement-refund-request"),
    path("customer-portal/<str:token>/refund-requests/<int:request_id>/respond/", CustomerPortalRefundRequestResponseView.as_view(), name="customer-portal-refund-request-respond"),
    path("customer-portal/<str:token>/agreements/<int:agreement_id>/disputes/", CustomerPortalAgreementDisputeView.as_view(), name="customer-portal-agreement-dispute"),
    path("customer-portal/<str:token>/agreements/<int:agreement_id>/review/", CustomerPortalReviewSubmitView.as_view(), name="customer-portal-review-submit"),
    path("agreements/<int:agreement_id>/amendment-requests/", ContractorAgreementAmendmentRequestView.as_view(), name="contractor-agreement-amendment-request"),
    path("agreements/<int:agreement_id>/refund-requests/", ContractorAgreementRefundRequestView.as_view(), name="contractor-agreement-refund-request"),
    path("refund-requests/<int:request_id>/respond/", ContractorRefundRequestResponseView.as_view(), name="contractor-refund-request-respond"),
    path("agreements/<int:agreement_id>/amendment-requests/improve/", ContractorAgreementAmendmentImproveView.as_view(), name="contractor-agreement-amendment-improve"),
    path("amendment-requests/<int:request_id>/respond/", AmendmentRequestResponseView.as_view(), name="amendment-request-respond"),
    path("amendment-requests/<int:request_id>/apply/", ContractorAmendmentApplyView.as_view(), name="amendment-request-apply"),
    path("amendment-requests/<int:request_id>/notify/", ContractorAmendmentNotifyView.as_view(), name="contractor-amendment-notify"),
    path("amendment-requests/<int:request_id>/viewed/", AmendmentRequestViewedView.as_view(), name="amendment-request-viewed"),
    path("customer-portal/<str:token>/reimbursements/<int:reimbursement_id>/approve/", CustomerPortalReimbursementApproveView.as_view(), name="customer-portal-reimbursement-approve"),
    path("customer-portal/<str:token>/reimbursements/<int:reimbursement_id>/deny/", CustomerPortalReimbursementDenyView.as_view(), name="customer-portal-reimbursement-deny"),
    path("customer-portal/project/<int:project_id>/", CustomerProjectDashboardView.as_view(), name="customer-project-dashboard"),
    path("sms/automation/preview/", SMSAutomationPreviewView.as_view(), name="sms-automation-preview"),
    path("sms/opt-in/", SMSOptInView.as_view(), name="sms-opt-in"),
    path("sms/opt-out/", SMSOptOutView.as_view(), name="sms-opt-out"),
    path("sms/status/", SMSStatusView.as_view(), name="sms-status"),
    # -------------------------------------------------
    # Admin Panel
    # -------------------------------------------------
    path("admin/", include("adminpanel.urls")),

    # -------------------------------------------------
    # AI Disputes
    # -------------------------------------------------
    path("", include("projects.api.disputes_ai_urls")),

    # -------------------------------------------------
    # Project Templates
    # -------------------------------------------------
    path("templates/", TemplateListCreateView.as_view(), name="template-list-create"),
    path("templates/discover/", TemplateDiscoverView.as_view(), name="template-discover"),
    path("templates/recommend/", TemplateRecommendView.as_view(), name="template-recommend"),
    path("templates/<int:pk>/", TemplateDetailView.as_view(), name="template-detail"),
    path(
        "templates/<int:pk>/visibility/",
        TemplateVisibilityUpdateView.as_view(),
        name="template-visibility-update",
    ),
    path(
        "templates/<int:pk>/suggest_pricing/",
        TemplateSuggestPricingView.as_view(),
        name="template-suggest-pricing",
    ),
    path(
        "templates/<int:pk>/apply_pricing/",
        TemplateApplyPricingView.as_view(),
        name="template-apply-pricing",
    ),
    path(
        "templates/ai/improve-description/",
        TemplateImproveDescriptionView.as_view(),
        name="template-ai-improve-description",
    ),
    path(
        "templates/ai/suggest-type-subtype/",
        TemplateSuggestTypeSubtypeView.as_view(),
        name="template-ai-suggest-type-subtype",
    ),
    path(
        "templates/ai/create-from-scope/",
        TemplateCreateFromScopeView.as_view(),
        name="template-ai-create-from-scope",
    ),
    path(
        "templates/ai/generate-materials/",
        TemplateGenerateMaterialsView.as_view(),
        name="template-ai-generate-materials",
    ),
    path(
        "agreements/<int:agreement_id>/apply-template/",
        ApplyTemplateToAgreementView.as_view(),
        name="agreement-apply-template",
    ),
    path(
        "agreements/new/apply-template/",
        ApplyTemplateToNewAgreementView.as_view(),
        name="agreement-apply-template-new",
    ),
    path(
        "agreements/<int:agreement_id>/save-as-template/",
        SaveAgreementAsTemplateView.as_view(),
        name="agreement-save-as-template",
    ),
    path(
        "agreements/<int:agreement_id>/update-source-template/",
        UpdateSourceTemplateFromAgreementView.as_view(),
        name="agreement-update-source-template",
    ),
    path(
        "agreements/<int:agreement_id>/reset-step1/",
        ResetAgreementStep1View.as_view(),
        name="agreement-reset-step1",
    ),

    # -------------------------------------------------
    # Direct Pay
    # -------------------------------------------------
    path("invoices/<int:pk>/direct_pay_link/", invoice_create_direct_pay_link),
    path("invoices/<int:pk>/direct_pay_email/", invoice_email_direct_pay_link),

    # -------------------------------------------------
    # Agreement utilities
    # -------------------------------------------------
    path("agreements/<int:agreement_id>/pdf/", agreement_pdf),
    path("agreements/access/<uuid:token>/", AgreementMagicAccessView.as_view(), name="agreement-magic-access"),
    path("agreements/access/<uuid:token>/pdf/", AgreementMagicPdfView.as_view(), name="agreement-magic-access-pdf"),
    path("agreements/<int:pk>/milestones/", agreement_milestones),
    path("agreements/public_sign/", agreement_public_sign),
    path("agreements/public_pdf/", agreement_public_pdf),

    # -------------------------------------------------
    # Agreement AI
    # -------------------------------------------------
    path("assistant/orchestrate/", ai_orchestrate_assistant),
    path("agreements/ai/description/", ai_agreement_description),
    path("agreements/ai/draft/", ai_draft_project),
    path("agreements/ai/classify/", ai_classify_project),
    path("agreements/<int:agreement_id>/ai/suggest-milestones/", ai_suggest_milestones),
    path("agreements/<int:agreement_id>/ai/refresh-pricing-estimate/", ai_refresh_pricing_estimate),
    path("agreements/<int:agreement_id>/estimate-preview/", agreement_estimate_preview),
    path(
        "agreements/<int:agreement_id>/refund/",
        AgreementRefundCompatView.as_view(),
    ),
    path(
        "agreements/<int:agreement_id>/send_final_agreement_link/",
        send_final_agreement_link_view,
    ),
    path(
        "agreements/<int:pk>/create_amendment/",
        create_amendment,
    ),

    # -------------------------------------------------
    # Agreement close-out / archive
    # -------------------------------------------------
    path(
        "agreements/<int:agreement_id>/closure_status/",
        AgreementClosureStatusView.as_view(),
    ),
    path(
        "agreements/<int:agreement_id>/close_and_archive/",
        AgreementCloseAndArchiveView.as_view(),
    ),
    path(
        "agreements/<int:agreement_id>/subcontractor-invitations/",
        AgreementSubcontractorInvitationsView.as_view(),
        name="agreement-subcontractor-invitations",
    ),
    path(
        "agreements/<int:agreement_id>/subcontractor-assignments/",
        AgreementSubcontractorAssignmentsView.as_view(),
        name="agreement-subcontractor-assignments",
    ),
    path(
        "agreements/<int:agreement_id>/draws/",
        AgreementDrawListCreateView.as_view(),
        name="agreement-draws",
    ),
    path(
        "agreements/<int:agreement_id>/external-payments/",
        AgreementExternalPaymentListView.as_view(),
        name="agreement-external-payments",
    ),
    path("draws/", ContractorDrawRequestListView.as_view(), name="draw-list"),
    path("draws/<int:draw_id>/submit/", DrawSubmitView.as_view(), name="draw-submit"),
    path("draws/<int:draw_id>/approve/", DrawApproveView.as_view(), name="draw-approve"),
    path("draws/<int:draw_id>/release/", DrawReleaseView.as_view(), name="draw-release"),
    path("draws/<int:draw_id>/reject/", DrawRejectView.as_view(), name="draw-reject"),
    path("draws/<int:draw_id>/resend_review/", DrawResendReviewEmailView.as_view(), name="draw-resend-review"),
    path(
        "draws/<int:draw_id>/request_changes/",
        DrawRequestChangesView.as_view(),
        name="draw-request-changes",
    ),
    path(
        "draws/<int:draw_id>/record_external_payment/",
        DrawRecordExternalPaymentView.as_view(),
        name="draw-record-external-payment",
    ),
    path("draws/magic/<uuid:token>/", MagicDrawRequestView.as_view(), name="draw-magic-view"),
    path("draws/magic/<uuid:token>/approve/", MagicDrawRequestApproveView.as_view(), name="draw-magic-approve"),
    path(
        "draws/magic/<uuid:token>/request_changes/",
        MagicDrawRequestChangesView.as_view(),
        name="draw-magic-request-changes",
    ),
    path(
        "agreements/<int:agreement_id>/subcontractor-invitations/<int:invitation_id>/revoke/",
        RevokeSubcontractorInvitationView.as_view(),
        name="revoke-subcontractor-invitation",
    ),
    path(
        "subcontractor-invitations/accept/<str:token>/",
        SubcontractorInvitationAcceptView.as_view(),
        name="subcontractor-invitation-accept",
    ),
    path(
        "subcontractors/",
        ContractorSubcontractorDirectoryView.as_view(),
        name="contractor-subcontractor-directory",
    ),
    path(
        "subcontractors/invite/",
        ContractorSubcontractorInviteView.as_view(),
        name="contractor-subcontractor-invite",
    ),
    path(
        "subcontractor-invitations/",
        ContractorSubcontractorInvitationsView.as_view(),
        name="contractor-subcontractor-invitations",
    ),
    path(
        "subcontractor-invitations/<int:invitation_id>/revoke/",
        ContractorSubcontractorInvitationRevokeView.as_view(),
        name="contractor-subcontractor-invitation-revoke",
    ),
    path(
        "subcontractor-assignments/",
        ContractorSubcontractorAssignmentsView.as_view(),
        name="contractor-subcontractor-assignments",
    ),
    path(
        "subcontractor-work-submissions/",
        ContractorSubcontractorWorkSubmissionListView.as_view(),
        name="contractor-subcontractor-work-submissions",
    ),
    path(
        "subcontractor-work-submissions/<int:submission_id>/review/",
        ContractorSubcontractorWorkReviewView.as_view(),
        name="contractor-subcontractor-work-review",
    ),

    # -------------------------------------------------
    # Funding
    # -------------------------------------------------
    path("agreements/<int:pk>/send_funding_link/", SendFundingLinkView.as_view()),
    path("agreements/<int:pk>/funding_preview/", AgreementFundingPreviewView.as_view()),
    path("funding/public_fund/", PublicFundingInfoView.as_view()),
    path("funding/create_payment_intent/", CreateFundingPaymentIntentView.as_view()),
    path("funding/receipt/", FundingReceiptView.as_view()),

    # -------------------------------------------------
    # Public Intake
    # -------------------------------------------------
    path("public-intake/", PublicIntakeView.as_view()),
    path("public-intake/improve-description/", PublicIntakeDescriptionImproveView.as_view()),
    path("public-intake/photos/", PublicIntakeClarificationPhotoUploadView.as_view()),
    path("public-intake/start/", PublicIntakeStartView.as_view()),
    path("public-intake/contractor-search/", PublicIntakeContractorSearchView.as_view()),
    path("public-intake/estimate-availability/", PublicEstimateAvailabilityView.as_view()),
    path("public-intake/estimate-appointment-request/", PublicEstimateAppointmentRequestView.as_view()),
    path("public-intake/select-contractor/", PublicIntakeSelectContractorView.as_view()),
    path("public-intake/send-contractor-invites/", PublicIntakeSendContractorInvitesView.as_view()),
    path("admin/contractor-search/", AdminContractorSearchView.as_view()),
    path("admin/contractor-search/capture/", AdminContractorSearchCaptureView.as_view()),
    path("admin/contractor-directory/", AdminContractorDirectoryView.as_view()),
    path("admin/contractor-directory/import-preview/", AdminContractorDirectoryImportPreviewView.as_view()),
    path("admin/contractor-directory/import-apply/", AdminContractorDirectoryImportApplyView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/archive/", AdminContractorDirectoryArchiveView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/restore/", AdminContractorDirectoryRestoreView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/outreach-log/", AdminContractorDirectoryOutreachLogView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/claim-link/", AdminContractorDirectoryClaimLinkView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/join-invite/", AdminContractorDirectoryJoinInviteView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/mark-claimed/", AdminContractorDirectoryManualClaimView.as_view()),
    path("admin/contractor-directory/<int:entry_id>/", AdminContractorDirectoryView.as_view()),
    path("admin/contractor-opportunities/", AdminContractorOpportunityListView.as_view()),
    path("contractor-opportunities/", ContractorBidsView.as_view()),
    path("contractor/service-area-opportunities/", ContractorServiceAreaOpportunitiesView.as_view()),
    path("contractor-opportunities/estimate-appointments/", OpportunityEstimateAppointmentCreateView.as_view()),
    path("contractor-opportunities/estimate-appointments/<int:appointment_id>/transition/", OpportunityEstimateAppointmentTransitionView.as_view()),
    path("estimate-availability/", EstimateAvailabilityWindowListView.as_view()),
    path("estimate-availability/<int:window_id>/", EstimateAvailabilityWindowDetailView.as_view()),
    path("contractor-opportunities/<int:opportunity_id>/accept/", ContractorOpportunityAcceptView.as_view()),
    path("contractor-opportunities/<int:opportunity_id>/decline/", ContractorOpportunityDeclineView.as_view()),
    path("contractor-opportunities/<int:opportunity_id>/create-agreement-draft/", ContractorOpportunityAgreementDraftView.as_view()),
    path("proposals/", ProposalListCreateView.as_view()),
    path("proposals/<int:proposal_id>/", ProposalDetailView.as_view()),
    path("proposals/<int:proposal_id>/delete-draft/", ProposalDeleteDraftView.as_view()),
    path("proposals/<int:proposal_id>/cancel/", ProposalCancelView.as_view()),
    path("proposals/<int:proposal_id>/appointment/", ProposalAppointmentView.as_view()),
    path("proposals/<int:proposal_id>/pricing-benchmark/", ProposalPricingBenchmarkView.as_view()),
    path("proposals/<int:proposal_id>/customer-preview/", ProposalCustomerPreviewView.as_view()),
    path("proposals/<int:proposal_id>/send-review/", ProposalSendReviewView.as_view()),
    path("proposals/<int:proposal_id>/messages/", ProposalMessageView.as_view()),
    path("proposal-reviews/<str:token>/", PublicProposalReviewView.as_view()),
    path("proposal-reviews/<str:token>/messages/", PublicProposalMessageView.as_view()),
    path("proposal-portal-activations/<str:token>/", ProposalPortalActivationView.as_view()),
    path("proposals/<int:proposal_id>/line-items/", ProposalLineItemListCreateView.as_view()),
    path("proposals/<int:proposal_id>/apply-template-pricing/", ProposalTemplatePricingApplyView.as_view()),
    path("proposals/<int:proposal_id>/line-items/<int:line_item_id>/", ProposalLineItemDetailView.as_view()),
    path("proposals/<int:proposal_id>/measurements/", ProposalMeasurementListCreateView.as_view()),
    path("proposals/<int:proposal_id>/measurements/<int:measurement_id>/", ProposalMeasurementDetailView.as_view()),
    path("proposals/<int:proposal_id>/attachments/", ProposalAttachmentListCreateView.as_view()),
    path("proposals/<int:proposal_id>/attachments/<int:attachment_id>/", ProposalAttachmentDetailView.as_view()),
    path("crew-recommendations/preview/", CrewRecommendationPreviewView.as_view()),
    path("crew-recommendations/drafts/", CrewAssignmentDraftCreateView.as_view()),
    path("crew-recommendations/drafts/<int:draft_id>/validate-apply/", CrewAssignmentDraftValidateApplyView.as_view()),
    path("crew-recommendations/drafts/<int:draft_id>/apply/", CrewAssignmentDraftApplyView.as_view()),
    path("contractor-activation-summary/", ContractorActivationSummaryView.as_view()),
    path("contractor-activation-summary/dismiss/", ContractorActivationSummaryDismissView.as_view()),
    path("contractors/directory-claim/<uuid:token>/", ContractorDirectoryClaimView.as_view()),

    # -------------------------------------------------
    # Owner → employee assignment
    # -------------------------------------------------
    path("assignments/agreements/<int:agreement_id>/assign/", assign_agreement),
    path("assignments/agreements/<int:agreement_id>/unassign/", unassign_agreement),
    path("assignments/milestones/<int:milestone_id>/assign/", assign_milestone),
    path("assignments/milestones/<int:milestone_id>/unassign/", unassign_milestone),
    path("assignments/check-conflicts/", check_assignment_conflicts),

    path("assignments/agreements/<int:agreement_id>/status/", agreement_assignment_status),
    path("assignments/milestones/<int:milestone_id>/status/", milestone_assignment_status),
    path("assignments/calendar/", AssignmentCalendarView.as_view()),

    # -------------------------------------------------
    # Subaccount schedules
    # -------------------------------------------------
    path("subaccounts/<int:subaccount_id>/schedule/", subaccount_schedule),
    path("subaccounts/<int:subaccount_id>/schedule/exceptions/", add_schedule_exception),
    path(
        "subaccounts/<int:subaccount_id>/schedule/exceptions/<int:exception_id>/",
        delete_schedule_exception,
    ),

    # -------------------------------------------------
    # Employee dashboard
    # -------------------------------------------------
    path("workforce/catalog/", WorkforceCatalogView.as_view()),
    path("workforce/assignments/", WorkforceAssignmentsView.as_view()),
    path("team/workload/", WorkforceAssignmentsView.as_view()),
    path("employee/profile/", EmployeeMeProfileView.as_view()),
    path("employee/milestones/", my_milestones),
    path("subcontractor/milestones/my-assigned/", my_assigned_subcontractor_work),
    path("subcontractor/payout-account/status/", SubcontractorPayoutAccountStatusView.as_view()),
    path("subcontractor/payout-account/start/", SubcontractorPayoutAccountStartView.as_view()),
    path("subcontractor/payout-account/manage/", SubcontractorPayoutAccountManageView.as_view()),
    path(
        "subcontractor/milestones/<int:milestone_id>/",
        subcontractor_milestone_detail,
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/comments/",
        subcontractor_milestone_comments,
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/files/",
        subcontractor_milestone_files,
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/request-review/",
        subcontractor_request_review,
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/submit-completion/",
        subcontractor_submit_completion,
    ),
    path(
        "milestones/<int:milestone_id>/subcontractor-agreement/",
        MilestoneSubcontractorAgreementView.as_view(),
        name="milestone-subcontractor-agreement",
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/agreement/",
        SubcontractorMilestoneAgreementView.as_view(),
        name="subcontractor-milestone-agreement",
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/agreement/accept/",
        SubcontractorMilestoneAgreementAcceptView.as_view(),
        name="subcontractor-milestone-agreement-accept",
    ),
    path(
        "subcontractor/milestones/<int:milestone_id>/agreement/decline/",
        SubcontractorMilestoneAgreementDeclineView.as_view(),
        name="subcontractor-milestone-agreement-decline",
    ),
    path("milestones/reviewer-queue/", reviewer_queue),
    path("milestones/<int:milestone_id>/submit-work/", submit_work_for_review),
    path("milestones/<int:milestone_id>/approve-work/", approve_work_submission),
    path("milestones/<int:milestone_id>/send-back-work/", send_back_work_submission),
    path("milestones/<int:milestone_id>/execute-subcontractor-payout/", ExecuteMilestonePayoutView.as_view()),
    path("milestones/<int:milestone_id>/retry-subcontractor-payout/", RetryMilestonePayoutView.as_view()),
    path("milestones/<int:milestone_id>/reset-subcontractor-payout/", ResetMilestonePayoutView.as_view()),
    path("subcontractor-agreements/<int:agreement_id>/release-payment/", ReleaseSubcontractorPaymentView.as_view()),
    path("employee/milestones/<int:milestone_id>/", milestone_detail),
    path("employee/milestones/<int:milestone_id>/comments/", add_comment),
    path("employee/milestones/<int:milestone_id>/comments/<int:comment_id>/", update_or_delete_comment),
    path("employee/milestones/<int:milestone_id>/files/", upload_file),
    path("employee/milestones/<int:milestone_id>/files/<int:file_id>/", delete_file),
    path("employee/milestones/<int:milestone_id>/complete/", mark_milestone_complete),

    path("employee/agreements/", my_agreements),
    path("employee/agreements/<int:agreement_id>/", employee_agreement_detail),

    # -------------------------------------------------
    # Contractor dashboards
    # -------------------------------------------------
    path(
        "business/contractor/summary/",
        BusinessDashboardSummaryAPIView.as_view(),
        name="contractor_business_summary",
    ),
    path(
        "business/contractor/drilldown/",
        BusinessDashboardDrilldownAPIView.as_view(),
        name="contractor_business_drilldown",
    ),
    path(
        "templates/ai/improve-milestone-descriptions/",
        TemplateImproveMilestoneDescriptionsView.as_view(),
        name="template-ai-improve-milestone-descriptions",
    ),
    path(
        "business/contractor/insights-goals/",
        ContractorInsightsGoalsAPIView.as_view(),
        name="contractor_insights_goals",
    ),
    path(
        "business/contractor/insights-goals/<int:goal_id>/",
        ContractorInsightsGoalDetailAPIView.as_view(),
        name="contractor_insights_goal_detail",
    ),
    path(
        "business/contractor/insights-preferences/",
        ContractorInsightsPreferenceAPIView.as_view(),
        name="contractor_insights_preferences",
    ),
    path(
        "business-dashboard/export/revenue/",
        BusinessDashboardRevenueExportView.as_view(),
        name="business_dashboard_export_revenue",
    ),
    path(
        "business-dashboard/export/fees/",
        BusinessDashboardFeesExportView.as_view(),
        name="business_dashboard_export_fees",
    ),
    path(
        "business-dashboard/export/payouts/",
        BusinessDashboardPayoutsExportView.as_view(),
        name="business_dashboard_export_payouts",
    ),
    path(
        "business-dashboard/export/jobs/",
        BusinessDashboardCompletedJobsExportView.as_view(),
        name="business_dashboard_export_jobs",
    ),
    path(
        "dashboard/operations/",
        ContractorOperationsDashboardView.as_view(),
        name="contractor_operations_dashboard",
    ),
    path("payouts/history/", ContractorPayoutHistoryView.as_view()),
    path("payouts/history/<int:payout_id>/", ContractorPayoutDetailView.as_view()),
    path("payouts/history/export/", ContractorPayoutHistoryExportView.as_view()),
    path("contractor/payout-history/", ContractorCompletedPayoutHistoryView.as_view()),

    # -------------------------------------------------
    # Public dispute decision
    # -------------------------------------------------
    path("disputes/public/<int:dispute_id>/", public_dispute_detail),
    path("disputes/public/<int:dispute_id>/qualification/", public_dispute_qualification),
    path("disputes/public/<int:dispute_id>/escrow-allocations/<int:allocation_id>/authorize/", public_dispute_allocation_authorize),
    path("disputes/public/<int:dispute_id>/work-pauses/<int:pause_id>/respond/", public_dispute_work_pause_respond),
    path("disputes/public/<int:dispute_id>/claims/<int:claim_id>/access/", public_dispute_claim_access),
    path("disputes/public/<int:dispute_id>/external-documents/", public_dispute_external_document),
    path("disputes/public/<int:dispute_id>/messages/", public_dispute_message),
    path("disputes/public/<int:dispute_id>/accept/", public_dispute_accept),
    path("disputes/public/<int:dispute_id>/reject/", public_dispute_reject),

    # -------------------------------------------------
    # Contractor public presence
    # -------------------------------------------------
    path("contractor/public-profile/", ContractorPublicProfileManageView.as_view()),
    path("contractor/public-profile/qr/", ContractorPublicProfileQrView.as_view()),
    path("contractor/gallery/", ContractorGalleryListCreateView.as_view()),
    path("contractor/gallery/<int:item_id>/", ContractorGalleryDetailView.as_view()),
    path("contractor/reviews/", ContractorReviewListCreateView.as_view()),
    path("contractor/reviews/<int:review_id>/", ContractorReviewDetailView.as_view()),
    path("contractor/public-leads/", ContractorPublicLeadListView.as_view()),
    path("contractor/public-leads/<int:lead_id>/", ContractorPublicLeadDetailView.as_view()),
    path("contractor/public-leads/<int:lead_id>/accept/", ContractorPublicLeadAcceptView.as_view()),
    path("contractor/public-leads/<int:lead_id>/reject/", ContractorPublicLeadRejectView.as_view()),
    path("contractor/public-leads/<int:lead_id>/analyze/", ContractorPublicLeadAnalyzeView.as_view()),
    path("contractor/public-leads/<int:lead_id>/send-intake/", ContractorPublicLeadSendIntakeView.as_view()),
    path("contractor/public-leads/<int:lead_id>/create-agreement/", ContractorPublicLeadCreateAgreementView.as_view()),
    path("contractor/public-leads/<int:lead_id>/convert-homeowner/", ContractorPublicLeadConvertHomeownerView.as_view()),
    path("contractor/bids/", ContractorBidsView.as_view()),
    path("public/contractors/<slug:slug>/", PublicContractorProfileBySlugView.as_view()),
    path("public/contractors/<slug:slug>/gallery/", PublicContractorGalleryView.as_view()),
    path("public/contractors/<slug:slug>/rating/", PublicContractorRatingView.as_view()),
    path("public/contractors/<slug:slug>/reviews/", PublicContractorReviewsView.as_view()),
    path("public/contractors/<slug:slug>/request-quote/", PublicContractorQuoteRequestView.as_view()),
    path("public/contractors/<slug:slug>/request-quote/improve-description/", PublicContractorQuoteDescriptionImproveView.as_view()),
    path("public/contractors/<slug:slug>/intake/", PublicContractorIntakeView.as_view()),
    path("public/contractors/<slug:slug>/qr/", PublicContractorQrView.as_view()),
    path("public/websites/<slug:slug>/intake/", PublicWebsiteIntakeView.as_view(), name="public-website-intake"),
    path("public/websites/<slug:slug>/", PublicWebsiteView.as_view(), name="public-website"),
    path("public/websites/<slug:slug>/<slug:page_slug>/", PublicWebsiteView.as_view(), name="public-website-page"),

    # -------------------------------------------------
    # Misc
    # -------------------------------------------------
    path("notifications/", NotificationListView.as_view()),
    path("notifications/unread-count/", NotificationUnreadCountView.as_view()),
    path("notifications/<int:pk>/read/", NotificationMarkReadView.as_view()),
    path("notifications/mark-all-read/", NotificationMarkAllReadView.as_view()),
    path("contractors/me/", ContractorMeView.as_view()),
    path("contractors/me/deactivate/", ContractorDeactivateView.as_view()),
    path("contractors/generate-profile/", ContractorPublicProfileGenerateView.as_view()),
    path("contractors/onboarding/setup/", ContractorOnboardingSetupView.as_view()),
    path("workspace-context/", WorkspaceContextView.as_view(), name="workspace-context"),
    path("projects/workspace-context/", WorkspaceContextView.as_view(), name="workspace-context-legacy"),
    path("contractors/onboarding/", ContractorOnboardingView.as_view()),
    path("contractors/onboarding/events/", ContractorOnboardingEventView.as_view()),
    path("contractors/claim/<uuid:token>/", ContractorDiscoveryClaimView.as_view()),
    path(
        "contractors/onboarding/dismiss-stripe-prompt/",
        ContractorOnboardingDismissStripePromptView.as_view(),
    ),
    path("compliance/profile-preview/", ContractorCompliancePreviewView.as_view()),

    path("milestones/calendar/", MilestoneCalendarView.as_view()),
    path("appointments/calendar/", EstimateAppointmentCalendarView.as_view()),
    path("estimate-appointments/<int:appointment_id>/send-confirmation/", ContractorEstimateAppointmentConfirmationView.as_view()),
    path("estimate-appointments/<int:appointment_id>/calendar.ics", ContractorEstimateAppointmentIcsView.as_view()),
    path("public/estimate-appointments/<str:token>/", PublicEstimateAppointmentConfirmationView.as_view()),
    path("public/estimate-appointments/<str:token>/calendar.ics", PublicEstimateAppointmentIcsView.as_view()),
    path("agreements/calendar/", AgreementCalendarView.as_view()),

    path("invoices/<int:pk>/pdf/", InvoicePDFView.as_view()),
    path("contractors/<int:pk>/public/", ContractorPublicProfileView.as_view()),

    path("agreements/merge/", MergeAgreementsView.as_view()),
    path("agreements/bulk-delete/", BulkDeleteAgreementsView.as_view()),

    # -------------------------------------------------
    # Magic invoice
    # -------------------------------------------------
    path("invoices/magic/<uuid:token>/", MagicInvoiceView.as_view()),
    path("invoices/magic/<uuid:token>/approve/", MagicInvoiceApproveView.as_view()),
    path("invoices/magic/<uuid:token>/dispute/", MagicInvoiceDisputeView.as_view()),
    path("invoices/magic/<uuid:token>/pdf/", MagicInvoicePDFView.as_view()),

    path("whoami/", WhoAmIView.as_view()),

    # -------------------------------------------------
    # Routers
    # -------------------------------------------------
    path("", include(router.urls)),
    path("", include(milestone_router.urls)),
    path("", include(agreements_router.urls)),

    path("", include("projects.urls_invites")),
]

urlpatterns += [
    path("website-client-drafts/<int:project_id>/<uuid:revision_id>/<str:access>/<path:name>",
         client_draft_file, name=CLIENT_PREVIEW_ROUTE),
    path("website-service-projects/<int:pk>/menu/", OwnerMenuView.as_view()),
    path("website-service-projects/<int:pk>/menu/publish/", OwnerMenuPublishView.as_view()),
    path("website-service-projects/<int:pk>/menu/unpublish/", OwnerMenuUnpublishView.as_view()),
    path("website-service-projects/<int:pk>/menu/photos/", OwnerMenuPhotoView.as_view()),
    path("website-service-projects/<int:pk>/menu/photos/<uuid:photo_id>/", OwnerMenuPhotoView.as_view()),
    path("public/restaurant-menus/<uuid:public_id>/", PublicMenuView.as_view()),
    path("public/restaurant-menus/<uuid:public_id>/photos/<uuid:photo_id>/", PublicMenuPhotoView.as_view()),
    re_path(
        r"^agreements/(?P<pk>\d+)/preview_pdf/?$",
        AgreementViewSet.as_view({"get": "preview_pdf"}),
    ),
    re_path(
        r"^agreements/(?P<pk>\d+)/preview_link/?$",
        AgreementViewSet.as_view({"get": "preview_link"}),
    ),
    re_path(
        r"^agreements/(?P<pk>\d+)/acknowledge/?$",
        AgreementViewSet.as_view({"post": "acknowledge"}),
    ),
]

