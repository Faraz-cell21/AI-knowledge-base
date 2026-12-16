import { Boxes, FileText, Layers, LayoutDashboard, MessageSquare, Settings } from "lucide-react";
import { Link, NavLink } from "react-router-dom";

const navigation = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard },
  { label: "Knowledge bases", path: "/knowledge-bases", icon: Boxes },
  { label: "Documents", path: "/documents", icon: FileText },
  { label: "Chat", path: "/chat", icon: MessageSquare },
  { label: "Settings", path: "/settings", icon: Settings },
];

export function Sidebar({ controls }: { controls: React.ReactNode }) {
  return (
    <aside className="min-w-0 bg-sidebar px-4 pt-4 pb-3 text-white lg:sticky lg:top-0 lg:min-h-dvh lg:self-start lg:px-5 lg:py-7">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-2 lg:mb-10">
        <Link aria-label="Universal AI Knowledge Base home" to="/" className="flex items-center gap-3 rounded-lg focus-visible:outline-accent">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-sidebar">
            <Layers size={21} aria-hidden="true" />
          </span>
          <span className="grid leading-tight">
            <span className="text-sm font-semibold">Knowledge Base</span>
            <span className="mt-0.5 text-xs text-sidebar-text">Universal AI</span>
          </span>
        </Link>
        <div className="flex flex-wrap items-center gap-2 lg:hidden">{controls}</div>
      </div>
      <nav aria-label="Workspace" className="flex flex-wrap gap-1 lg:flex-col lg:gap-1.5">
        {navigation.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `flex min-h-10 items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors focus-visible:outline-accent lg:px-3 ${
                isActive ? "bg-accent text-sidebar" : "text-sidebar-text hover:bg-white/10 hover:text-white"
              }`
            }
          >
            <Icon size={17} aria-hidden="true" className="shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
