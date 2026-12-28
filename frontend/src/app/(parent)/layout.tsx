"use client";

import React from "react";
import DashboardLayout, { NavItem } from "@/components/DashboardLayout";
import RoleGuard from "@/components/RoleGuard";
import { useParentHistoryTracking } from "./parent/_lib/parent-history-guard";

// Thêm màn hình mới: thêm một mục vào menu này và một thư mục route cùng tên.
const PARENT_MENU_ITEMS: NavItem[] = [
  { label: "Học sinh của tôi", href: "/parent/students", icon: "School" },
  {
    label: "Tin tìm gia sư",
    href: "/parent/jobs",
    icon: "Clipboard",
    matchPrefixes: [{ prefix: "/parent/candidates", breadcrumbLabel: "Hồ sơ ứng viên" }],
  },
  { label: "Lộ trình và buổi học", href: "/parent/roadmaps", icon: "Clock" },
  { label: "Học phí", href: "/parent/payments", icon: "FileText" },
  { label: "Tin nhắn", href: "/parent/chat", icon: "Heart" },
  { label: "Báo cáo vi phạm", href: "/parent/reports", icon: "Alert" },
  { label: "Thông báo", href: "/parent/notifications", icon: "Info" },
  { label: "Tài khoản cá nhân", href: "/parent/account", icon: "User" },
];

export default function ParentLayout({ children }: { children: React.ReactNode }) {
  useParentHistoryTracking();
  return (
    <RoleGuard allowedRole="Parent">
      <DashboardLayout portalName="Cổng Phụ Huynh" groupTitle="Phụ huynh" menuItems={PARENT_MENU_ITEMS}>
        {children}
      </DashboardLayout>
    </RoleGuard>
  );
}
