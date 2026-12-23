import argparse
import os
from collections.abc import Sequence

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.demo.seeder import reset_demo_data, seed_demo_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.demo",
        description="Nạp hoặc đặt lại dữ liệu demo trọn vòng đời cho 3 vai trò (S10-03, S14-03).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    seed_cmd = sub.add_parser("seed", help="Nạp dữ liệu demo (idempotent).")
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
        if args.command == "reset":
            reset_demo_data(db)
            print("Đã xóa sạch dữ liệu demo.")
            return 0

        summary = seed_demo_data(
            db,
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
