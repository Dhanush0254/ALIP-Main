import { AnimatePresence, motion, useIsPresent } from "framer-motion";
import {
  BarChart3,
  BookOpen,
  CalendarDays,
  CalendarRange,
  LayoutDashboard,
  LogOut,
  Menu as MenuIcon,
  MessageSquareText,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  RotateCcw,
  Settings,
  Sun,
} from "lucide-react";
import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate, useOutlet } from "react-router";

import { Logo } from "@/components/brand/Logo";
import { PageTransition } from "@/components/motion/PageTransition";
import { Button, IconButton } from "@/components/ui/Button";
import { Avatar } from "@/components/ui/Avatar";
import { Breadcrumbs } from "@/components/ui/Navigation";
import { Drawer } from "@/components/ui/Overlay";
import { Menu, Tooltip } from "@/components/ui/Popups";
import { useAuth } from "@/lib/auth";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";

export const NAV = [
  { to: "/app", label: "Dashboard", short: "Today", icon: LayoutDashboard, end: true, match: ["/app"] },
  { to: "/app/semester", label: "My Semester", short: "Semester", icon: CalendarDays, match: ["/app/semester", "/app/setup"] },
  { to: "/app/subjects", label: "My Subjects", short: "Subjects", icon: BookOpen, match: ["/app/subjects", "/app/units", "/app/topics"] },
  { to: "/app/planner", label: "Study Planner", short: "Planner", icon: CalendarRange, match: ["/app/planner"] },
  { to: "/app/revision", label: "Revision", short: "Revise", icon: RotateCcw, match: ["/app/revision"] },
  { to: "/app/progress", label: "My Progress", short: "Progress", icon: BarChart3, match: ["/app/progress"] },
  { to: "/app/tutor", label: "Ask Tutor", short: "Tutor", icon: MessageSquareText, match: ["/app/tutor"] },
  { to: "/app/settings", label: "Settings", short: "Settings", icon: Settings, match: ["/app/settings"] },
];

function sectionFor(pathname: string) {
  const parts = pathname.split("/").filter(Boolean);
  const base = `/${parts.slice(0, 2).join("/")}`;
  return NAV.find((n) => n.match.includes(base)) ?? NAV[0];
}

/* ---- breadcrumb label for detail pages (e.g. the policy's name) ---- */
const CrumbContext = createContext<(label: string | null) => void>(() => undefined);

/** Detail pages call this to show their own name as the last breadcrumb. */
export function useBreadcrumb(label: string | null | undefined) {
  const set = useContext(CrumbContext);
  useEffect(() => {
    set(label ?? null);
    return () => set(null);
  }, [label, set]);
}

const COLLAPSE_KEY = "alip-sidebar-collapsed";

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  return (
    <aside
      className={cn(
        "sticky top-0 z-30 hidden h-dvh shrink-0 flex-col transition-[width] duration-200 lg:flex",
        collapsed ? "w-[68px]" : "w-60",
      )}
    >
      <div className="flex h-full flex-col border-r border-border bg-surface px-2.5 py-4">
        <div className={cn("mb-6 flex items-center", collapsed ? "justify-center" : "justify-between px-2")}>
          <Link to="/app" aria-label="ALIP dashboard">
            <Logo compact={collapsed} />
          </Link>
        </div>
        <NavLinks collapsed={collapsed} />
        <div className="mt-auto space-y-3">
          <Button
            variant="ghost"
            size="sm"
            magnetic={false}
            onClick={onToggle}
            className={cn("w-full", collapsed ? "justify-center px-0" : "justify-start")}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
            {!collapsed && "Collapse"}
          </Button>
        </div>
      </div>
    </aside>
  );
}

function NavLinks({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const location = useLocation();
  const active = sectionFor(location.pathname);
  return (
    <nav className="flex flex-col gap-0.5" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon }) => {
        const isActive = active.to === to;
        const link = (
          <NavLink
            key={to}
            to={to}
            end
            onClick={onNavigate}
            aria-label={collapsed ? label : undefined}
            aria-current={isActive ? "page" : undefined}
            className={cn(
              "group relative flex h-9 items-center gap-3 rounded-lg px-2.5 text-sm font-medium transition-colors",
              collapsed && "justify-center px-0",
              isActive ? "bg-primary-soft text-violet-ink" : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            <Icon className="relative size-[18px] shrink-0" />
            {!collapsed && <span className="relative truncate">{label}</span>}
          </NavLink>
        );
        return collapsed ? (
          <Tooltip key={to} content={label} side="right">
            {link}
          </Tooltip>
        ) : (
          link
        );
      })}
    </nav>
  );
}

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const dark = resolvedTheme === "dark";
  return (
    <IconButton
      label={dark ? "Switch to light mode" : "Switch to dark mode"}
      onClick={() => {
        const next = dark ? "light" : "dark";
        setTheme(next);
      }}
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={dark ? "moon" : "sun"}
          initial={{ rotate: -90, opacity: 0, scale: 0.6 }}
          animate={{ rotate: 0, opacity: 1, scale: 1 }}
          exit={{ rotate: 90, opacity: 0, scale: 0.6 }}
          transition={{ duration: 0.2 }}
          className="grid place-items-center"
        >
          {dark ? <Moon /> : <Sun />}
        </motion.span>
      </AnimatePresence>
    </IconButton>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;
  return (
    <Menu
      trigger={
        <button type="button" className="flex h-10 items-center gap-2 rounded-xl px-1.5 transition-colors hover:bg-muted" aria-label="Account menu">
          <Avatar name={user.display_name || user.username} />
          <span className="hidden max-w-[140px] truncate text-sm font-medium md:inline">{user.display_name || user.username}</span>
        </button>
      }
      header={
        <>
          <div className="truncate text-sm font-medium">{user.display_name || user.username}</div>
          <div className="truncate text-xs text-muted-foreground">@{user.username}</div>
        </>
      }
      items={[
        { label: "Settings", icon: <Settings />, onSelect: () => navigate("/app/settings") },
        {
          label: "Sign out",
          icon: <LogOut />,
          onSelect: () => {
            void logout().then(() => navigate("/login"));
          },
        },
      ]}
    />
  );
}

export function Topbar({ onOpenMenu, crumb }: { onOpenMenu: () => void; crumb: string | null }) {
  const location = useLocation();
  const items = useMemo(() => {
    const parts = location.pathname.split("/").filter(Boolean);
    const section = sectionFor(location.pathname);
    const list: { label: string; to?: string }[] = [{ label: section.label, to: section.to }];
    if (crumb) list.push({ label: crumb });
    else if (parts.length > 2) list.push({ label: "Details" });
    return list;
  }, [location.pathname, crumb]);

  return (
    <header className="sticky top-0 z-20 border-b border-border bg-[color-mix(in_srgb,var(--background)_92%,transparent)] backdrop-blur-sm">
      <div className="flex h-14 items-center gap-2 px-3 sm:px-6 lg:px-8">
        <IconButton label="Open menu" className="lg:hidden" onClick={onOpenMenu}>
          <MenuIcon />
        </IconButton>
        <Link to="/app" className="shrink-0 lg:hidden" aria-label="ALIP dashboard">
          <Logo compact />
        </Link>
        <Breadcrumbs items={items} className="ml-1 hidden sm:block" />
        <div className="ml-auto flex items-center gap-1">
          <ThemeToggle />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

function BottomBar() {
  const location = useLocation();
  const active = sectionFor(location.pathname);
  const items = NAV.slice(0, 5);
  return (
    <nav aria-label="Quick navigation" className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden">
      <div className="mx-auto flex max-w-lg items-center justify-around px-1 py-1">
        {items.map(({ to, short, icon: Icon }) => {
          const isActive = active.to === to;
          return (
            <NavLink
              key={to}
              to={to}
              end
              aria-current={isActive ? "page" : undefined}
              className={cn(
                "relative flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-lg py-1.5 text-[10.5px] font-medium transition-colors",
                isActive ? "text-violet-ink" : "text-muted-foreground",
              )}
            >
              <Icon className="relative size-5" />
              <span className="relative truncate">{short}</span>
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}

/** Keeps rendering the outgoing route while its exit animation plays (an <Outlet> would already show the new route). */
function FrozenOutlet() {
  const outlet = useOutlet();
  const present = useIsPresent();
  const last = useRef(outlet);
  if (present) last.current = outlet;
  return last.current;
}

export function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [crumb, setCrumb] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(COLLAPSE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const location = useLocation();
  const routeKey = location.pathname.split("/").slice(0, 3).join("/");

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [routeKey]);

  return (
    <CrumbContext.Provider value={setCrumb}>
      <a href="#main" className="sr-only z-[90] rounded-lg bg-popover px-3 py-2 focus:not-sr-only focus:fixed focus:left-3 focus:top-3">
        Skip to content
      </a>
      <div className="flex min-h-dvh">
        <Sidebar
          collapsed={collapsed}
          onToggle={() =>
            setCollapsed((v) => {
              try {
                localStorage.setItem(COLLAPSE_KEY, v ? "0" : "1");
              } catch {
                /* ignore */
              }
              return !v;
            })
          }
        />
        <Drawer open={menuOpen} onOpenChange={setMenuOpen} side="left" title={<Logo />} description="Main navigation" className="w-72">
          <NavLinks onNavigate={() => setMenuOpen(false)} />
        </Drawer>
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar onOpenMenu={() => setMenuOpen(true)} crumb={crumb} />
          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 pb-24 pt-6 sm:px-6 lg:px-8 lg:pb-12">
            <AnimatePresence mode="wait" initial={false}>
              <PageTransition key={routeKey}>
                <FrozenOutlet />
              </PageTransition>
            </AnimatePresence>
          </main>
        </div>
      </div>
      <BottomBar />
    </CrumbContext.Provider>
  );
}
