from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.session_summary import SessionSummary


class AdminDashboardQueueResponse(BaseModel):
    pendingProfiles: int
    pendingRequests: int
    pendingVerifications: int
    openViolationReports: int
    openReputationFlags: int


class AdminDashboardRequestsResponse(BaseModel):
    created: int
    approved: int
    hired: int
    closed: int
    recruitingNow: int


class AdminDashboardFunnelResponse(BaseModel):
    applications: int
    viewed: int
    trialInvited: int
    hired: int


class AdminDashboardRoadmapsResponse(BaseModel):
    activeNow: int
    onTrack: int
    behind: int
    startedInRange: int
    endedInRange: int


class AdminDashboardAssessmentsResponse(BaseModel):
    count: int
    averageScore: float | None


class AdminDashboardTuitionResponse(BaseModel):
    invoiceCount: int
    invoicedAmount: int
    paidAmount: int
    overdueCount: int
    overdueAmount: int


class AdminDashboardSanctionsResponse(BaseModel):
    Warning: int
    FeatureLock: int
    PermanentBan: int


class AdminDashboardViolationsResponse(BaseModel):
    reportsCreated: int
    resolved: int
    dismissed: int
    sanctions: AdminDashboardSanctionsResponse


class AdminDashboardResponse(BaseModel):
    sessions: SessionSummary
    fromDate: date
    toDate: date
    generatedAtUtc: datetime
    queue: AdminDashboardQueueResponse
    requests: AdminDashboardRequestsResponse
    funnel: AdminDashboardFunnelResponse
    roadmaps: AdminDashboardRoadmapsResponse
    assessments: AdminDashboardAssessmentsResponse
    tuition: AdminDashboardTuitionResponse
    violations: AdminDashboardViolationsResponse
