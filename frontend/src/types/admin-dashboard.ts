import type { SessionSummary } from "./class-session";

export interface DashboardDateRange {
  fromDate: string;
  toDate: string;
}

export interface AdminDashboard extends DashboardDateRange {
  sessions: SessionSummary;
  generatedAtUtc: string;
  queue: {
    pendingProfiles: number;
    pendingRequests: number;
    pendingVerifications: number;
    openViolationReports: number;
    openReputationFlags: number;
  };
  requests: {
    created: number;
    approved: number;
    hired: number;
    closed: number;
    recruitingNow: number;
  };
  funnel: {
    applications: number;
    viewed: number;
    trialInvited: number;
    hired: number;
  };
  roadmaps: {
    activeNow: number;
    onTrack: number;
    behind: number;
    startedInRange: number;
    endedInRange: number;
  };
  assessments: {
    count: number;
    averageScore: number | null;
  };
  tuition: {
    invoiceCount: number;
    invoicedAmount: number;
    paidAmount: number;
    overdueCount: number;
    overdueAmount: number;
  };
  violations: {
    reportsCreated: number;
    resolved: number;
    dismissed: number;
    sanctions: {
      Warning: number;
      FeatureLock: number;
      PermanentBan: number;
    };
  };
}
