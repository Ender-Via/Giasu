import argparse
import os
from collections.abc import Sequence

from app.core.config import get_settings
from app.core.email_sender import get_email_sender
from app.db.session import SessionLocal
from app.demo.seeder import demo_uuid, reset_demo_data, seed_demo_data
from app.repositories.notifications import NotificationRepository
from app.repositories.tuition_invoices import TuitionInvoiceRepository
from app.services.notifications import NotificationService
from app.services.tuition_billing import TuitionBillingService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.demo",
        description="Nạp hoặc đặt lại dữ liệu demo trọn vòng đời cho 3 vai trò (S10-03, S14-03).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    seed_cmd = sub.add_parser("seed", help="Nạp dữ liệu demo (idempotent).")
    seed_cmd.add_argument(
        "--prepare-tuition",
        action="store_true",
        help="Khi nạp mới, để trống kỳ Toán tháng trước cho lệnh tuition hoặc worker tạo.",
    )
    sub.add_parser("tuition", help="Tạo kỳ tháng trước riêng cho lộ trình Toán demo.")
    seed_cmd.add_argument(
        "--reset",
        action="store_true",
        help="Xóa dữ liệu demo cũ trước khi nạp lại.",
    )
    seed_cmd.add_argument(
        "--ensure-supabase-auth",
        action="store_true",
        help="Đồng bộ tài khoản demo lên Supabase Auth bằng mật khẩu trong DEMO_USER_PASSWORD.",
    )
    seed_cmd.add_argument(
        "--ensure-local-auth-users",
        action="store_true",
        help="Chèn bản ghi tối thiểu vào auth.users trên PostgreSQL test cục bộ.",
    )

    sub.add_parser("reset", help="Xóa dữ liệu demo đã nạp theo mã định danh demo.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = get_settings()

    with SessionLocal() as db:
        if args.command == "tuition":
            billing = TuitionBillingService(
                TuitionInvoiceRepository(db),
                NotificationService(NotificationRepository(db), get_email_sender()),
            )
            count = billing.generate_monthly_invoices(roadmap_id=demo_uuid("roadmap:active_math"))
            if count:
                print(
                    "Đã tạo kỳ Toán tháng trước. Phụ huynh ghi nhận trong /parent/payments, "
                    "gia sư xác nhận trong /tutor/tuition."
                )
            else:
                print(
                    "Không tạo thêm kỳ. Kiểm tra kỳ đã có hoặc nạp bộ demo mới bằng "
                    "seed --prepare-tuition trên DB thử nghiệm."
                )
            return 0

        if args.command == "reset":
            reset_demo_data(db)
            print("Đã xóa sạch dữ liệu demo.")
            return 0

        summary = seed_demo_data(
            db,
            prepare_tuition=args.prepare_tuition,
            reset_first=bool(args.reset),
            ensure_local_auth=bool(args.ensure_local_auth_users),
            ensure_supabase_auth=bool(args.ensure_supabase_auth),
            supabase_password=os.getenv("DEMO_USER_PASSWORD"),
            settings=settings,
        )
        print(
            "Đã nạp dữ liệu demo thành công: "
            f"{summary.users_linked} tài khoản, "
            f"{summary.tutor_profiles} hồ sơ gia sư, "
            f"{summary.tutor_requests} tin tìm gia sư, "
            f"{summary.applications} phiếu ứng tuyển, "
            f"{summary.roadmaps} lộ trình, "
            f"{summary.sessions} buổi học, "
            f"{summary.tuition_invoices} kỳ học phí, "
            f"{summary.reviews} đánh giá, "
            f"{summary.violation_reports} báo cáo vi phạm."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
