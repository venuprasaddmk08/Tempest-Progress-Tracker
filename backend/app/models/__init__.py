"""
app/models/__init__.py
──────────────────────
Import all model modules so SQLAlchemy registers their metadata and
Alembic can discover them for autogenerate.

Add new model modules here as they are created in later phases.
"""
from app.models.enums import (  # noqa: F401
    AnnouncementScope,
    AnnouncementStatus,
    AppealStatus,
    AssignmentState,
    AssignmentStatus,
    AttendanceState,
    DayOfWeek,
    ExamStatus,
    ExamType,
    InvitationStatus,
    LeaveStatus,
    NotificationCategory,
    OutboxStatus,
    TimerStatus,
    TodoPriority,
    TodoStatus,
    TransferStatus,
    UserRole,
)
from app.models.user import (  # noqa: F401
    RefreshToken,
    StudentProfile,
    TeacherProfile,
    User,
)
from app.models.class_group import (  # noqa: F401
    ClassGroup,
    ClassMembership,
    ClassMessage,
    ClassShare,
    Invitation,
)
from app.models.timetable import (  # noqa: F401
    ScheduleException,
    TimetableSlot,
    TimetableTransfer,
)
from app.models.attendance import (  # noqa: F401
    AbsenceNotice,
    AttendanceAppeal,
    AttendanceCorrectionAudit,
    AttendanceRecord,
    AttendanceSession,
    LeaveAuditEntry,
    LeaveRequest,
)
from app.models.academics import (  # noqa: F401
    Assignment,
    AssignmentSubmission,
    Exam,
    ExamMark,
    ExamMarkAuditEntry,
)
from app.models.communication import (  # noqa: F401
    Announcement,
    AnnouncementAuditEntry,
    AnnouncementTarget,
    Notification,
    NotificationPreference,
    OutboxMessage,
    StudySession,
)
from app.models.productivity import (  # noqa: F401
    DailyGoal,
    TimerPreference,
    TimerSession,
    TodoItem,
)
