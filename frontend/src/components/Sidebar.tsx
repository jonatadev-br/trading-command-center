import React from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { cn } from '../lib/utils'
import {
  LayoutDashboard,
  Bot,
  Globe,
  Zap,
  FlaskConical,
  CreditCard,
  Briefcase,
  Shield,
  History,
  FileText,
  Database,
  Terminal,
  Settings,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

const icons: Record<string, React.ComponentType<{ className?: string }>> = {
  LayoutDashboard,
  Bot,
  Globe,
  Zap,
  FlaskConical,
  CreditCard,
  Briefcase,
  Shield,
  History,
  FileText,
  Database,
  Terminal,
  Settings,
}

interface SidebarProps {
  pages: Array<{ path: string; label: string; icon: string }>
  open: boolean
  collapsed: boolean
  onToggle: (open: boolean) => void
  onCollapse: (collapsed: boolean) => void
}

export function Sidebar({ pages, open, collapsed, onToggle, onCollapse }: SidebarProps) {
  const location = useLocation()

  if (collapsed) {
    return (
      <aside className="sidebar collapsed bg-dark-900 border-r border-dark-800 flex flex-col h-screen fixed left-0 top-0 z-50 transition-all duration-300">
        <div className="p-4 flex items-center justify-between border-b border-dark-800">
          <span className="font-mono text-accent-cyan font-bold text-lg">TCC</span>
          <button
            onClick={() => onCollapse(false)}
            className="p-1 rounded hover:bg-dark-800 text-dark-400 hover:text-dark-100 transition-colors"
            aria-label="Expand sidebar"
          >
            <ChevronRight className="w-5 h-5" />
          </button>
        </div>
        <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
          {pages.map((page) => {
            const Icon = icons[page.icon]
            const isActive = location.pathname === page.path || 
              (page.path !== '/' && location.pathname.startsWith(page.path))
            return (
              <NavLink
                key={page.path}
                to={page.path}
                onClick={() => onToggle(false)}
                className={cn(
                  'flex items-center justify-center p-2 rounded-lg transition-colors',
                  isActive
                    ? 'bg-accent-cyan/10 text-accent-cyan'
                    : 'text-dark-400 hover:text-dark-100 hover:bg-dark-800'
                )}
                title={page.label}
                aria-label={page.label}
              >
                <Icon className="w-5 h-5" />
              </NavLink>
            )
          })}
        </nav>
        <div className="p-4 border-t border-dark-800">
          <div className="w-8 h-8 rounded-full bg-dark-800 flex items-center justify-center mx-auto">
            <span className="text-xs font-mono text-dark-400">v1.0</span>
          </div>
        </div>
      </aside>
    )
  }

  return (
    <aside className={cn('sidebar bg-dark-900 border-r border-dark-800 flex flex-col h-screen fixed left-0 top-0 z-50 transition-all duration-300', open ? 'open' : '')}>
      <div className="p-4 flex items-center justify-between border-b border-dark-800">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-accent-cyan/10 flex items-center justify-center">
            <Zap className="w-5 h-5 text-accent-cyan" />
          </div>
          <span className="font-mono text-xl font-bold text-dark-100">TCC</span>
        </div>
        <button
          onClick={() => onCollapse(true)}
          className="p-1 rounded hover:bg-dark-800 text-dark-400 hover:text-dark-100 transition-colors"
          aria-label="Collapse sidebar"
        >
          <ChevronLeft className="w-5 h-5" />
        </button>
      </div>
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {pages.map((page) => {
          const Icon = icons[page.icon]
          const isActive = location.pathname === page.path || 
            (page.path !== '/' && location.pathname.startsWith(page.path))
          return (
            <NavLink
              key={page.path}
              to={page.path}
              onClick={() => onToggle(false)}
              className={cn(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors',
                isActive
                  ? 'bg-accent-cyan/10 text-accent-cyan'
                  : 'text-dark-400 hover:text-dark-100 hover:bg-dark-800'
              )}
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              <span className="font-medium text-sm">{page.label}</span>
            </NavLink>
          )
        })}
      </nav>
      <div className="p-4 border-t border-dark-800">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-dark-800 flex items-center justify-center">
            <span className="text-xs font-mono text-dark-400">v1.0</span>
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-dark-300 truncate">Trading Command Center</p>
            <p className="text-xs text-dark-500">Multi-Agent AI Platform</p>
          </div>
        </div>
      </div>
    </aside>
  )
}