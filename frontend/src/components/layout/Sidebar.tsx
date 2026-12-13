import { NavLink } from "react-router-dom";
import {
  BookOpen,
  Boxes,
  FileText,
  LayoutDashboard,
  MessageSquare,
  Settings,
  ShieldCheck,
} from "lucide-react";

const navigation = [
  {
    label: "Dashboard",
    path: "/",
    icon: LayoutDashboard,
  },
  {
    label: "Knowledge bases",
    path: "/knowledge-bases",
    icon: Boxes,
  },
  {
    label: "Documents",
    path: "/documents",
    icon: FileText,
  },
  {
    label: "AI chat",
    path: "/chat",
    icon: MessageSquare,
  },
];

export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-white/[0.07] bg-[#0d1220] lg:flex">
      <div className="flex h-20 items-center gap-3 border-b border-white/[0.07] px-6">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-300">
          <BookOpen size={21} />
        </div>

        <div>
          <p className="text-sm font-semibold tracking-tight">
            Universal AI
          </p>
          <p className="text-xs text-slate-500">Knowledge Base</p>
        </div>
      </div>

      <div className="flex-1 px-4 py-7">
        <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
          Workspace
        </p>

        <nav className="space-y-1">
          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
                    isActive
                      ? "bg-indigo-500/10 font-medium text-indigo-300"
                      : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200"
                  }`
                }
              >
                <Icon size={17} />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="mt-10">
          <p className="mb-3 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">
            Preferences
          </p>

          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors ${
                isActive
                  ? "bg-indigo-500/10 font-medium text-indigo-300"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200"
              }`
            }
          >
            <Settings size={17} />
            Settings
          </NavLink>
        </div>

        <div className="mt-10 rounded-xl border border-white/[0.07] bg-white/[0.025] p-4">
          <div className="mb-3 flex items-center gap-2 text-slate-300">
            <ShieldCheck size={17} className="text-emerald-400" />
            <span className="text-xs font-medium">Private workspace</span>
          </div>

          <p className="text-xs leading-5 text-slate-500">
            Your documents will be isolated within your own workspace.
          </p>
        </div>
      </div>

      <div className="border-t border-white/[0.07] p-5">
        <p className="text-xs font-medium text-slate-300">
          Local development
        </p>
        <p className="mt-1 text-[11px] text-slate-500">
          Development environment
        </p>
      </div>
    </aside>
  );
}