import { Boxes, FileText, LayoutDashboard, MessageSquare, Settings } from "lucide-react";
import { NavLink } from "react-router-dom";

const navigation = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Knowledge bases", path: "/knowledge-bases", icon: Boxes },
  { label: "Documents", path: "/documents", icon: FileText },
  { label: "Chat", path: "/chat", icon: MessageSquare },
  { label: "Settings", path: "/settings", icon: Settings },
];

export function Sidebar() {
  return (
    <aside className="min-w-0 border-b border-line bg-nav px-3 py-2 lg:border-r lg:border-b-0 lg:px-3 lg:py-5">
      <nav aria-label="Workspace" className="flex flex-wrap gap-1 lg:flex-col">
        {navigation.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `flex min-h-8 items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium lg:px-3 ${
                isActive ? "bg-brand text-white" : "text-brand hover:bg-brand-soft"
              }`
            }
          >
            <Icon size={15} aria-hidden="true" className="shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
