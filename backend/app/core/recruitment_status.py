from typing import Final, Literal

TutorRequestStatusName = Literal["PendingReview", "Rejected", "Recruiting", "Hired", "Closed"]
TutorApplicationStatusName = Literal[
    "Pending", "Viewed", "TrialInvited", "Hired", "NotHired", "Rejected", "Withdrawn"
]
REQUEST_EXPIRY_DAYS: Final = 30


class TutorRequestStatus:
    PENDING_REVIEW: Final = "PendingReview"
    REJECTED: Final = "Rejected"
    RECRUITING: Final = "Recruiting"
    HIRED: Final = "Hired"
    CLOSED: Final = "Closed"

    ALL: Final = (PENDING_REVIEW, REJECTED, RECRUITING, HIRED, CLOSED)
    EDITABLE: Final = (PENDING_REVIEW, REJECTED, RECRUITING)


class TutorApplicationStatus:
    PENDING: Final = "Pending"
    VIEWED: Final = "Viewed"
    TRIAL_INVITED: Final = "TrialInvited"
    HIRED: Final = "Hired"
    REJECTED: Final = "Rejected"
    NOT_HIRED: Final = "NotHired"
    WITHDRAWN: Final = "Withdrawn"

    WAITING: Final = (PENDING, VIEWED)
    CLOSE_TRANSITIONS: Final = {PENDING: REJECTED, VIEWED: REJECTED, TRIAL_INVITED: NOT_HIRED}
    OPEN: Final = tuple(CLOSE_TRANSITIONS)
    CHAT_ALLOWED: Final = (VIEWED, TRIAL_INVITED, HIRED)
