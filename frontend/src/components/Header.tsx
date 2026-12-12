import React from 'react'
import { cn } from '../lib/utils'
import { Menu, Bell, Wifi, WifiOff, Circle, User, LogOut, ChevronDown } from 'lucide-react'
import { useStore } from '../store/useStore'

interface HeaderProps {
  sidebarOpen: boolean
  onToggleSidebar: (open: boolean) => void
  sidebarCollapsed: boolean
  onToggleCollapse: (collapsed: boolean) => void
}

export function Header({ sidebarOpen, onToggleSidebar, sidebarCollapsed, onToggleCollapse }: HeaderProps) {
  const { systemStatus, notifications, removeNotification } = useStore()
  const [showNotifications, setShowNotifications] = React.useState(false)
  const [showUserMenu, setShowUserMenu] = React.useState(false)

  const unreadCount = notifications.filter(n => !n.read).length

  return (
    <header className="bg-dark-900/80 backdrop-blur-sm border-b border-dark-800 sticky top-0 z-40">
      <div className="flex items-center justify-between h-16 px-4 md:px-6">
        <div className="flex items-center gap-4">
          <button
            onClick={() => onToggleSidebar(!sidebarOpen)}
            className="md:hidden p-2 rounded-lg hover:bg-dark-800 text-dark-400 hover:text-dark-100 transition-colors"
            aria-label="Toggle sidebar"
          >
            <Menu className="w-6 h-6" />
          </button>
          <button
            onClick={() => onToggleCollapse(!sidebarCollapsed)}
            className="hidden md:flex p-2 rounded-lg hover:bg-dark-800 text-dark-400 hover:text-dark-100 transition-colors"
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {sidebarCollapsed ? (
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M9 18l6-6-6-6" />
              </svg>
            ) : (
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M15 18l-6-6 6-6" />
              </svg>
            )}
          </button>
        </div>

        <div className="flex-1 max-w-md mx-4 hidden md:block">
          <div className="relative">
            <input
              type="text"
              placeholder="Search symbols, strategies, agents..."
              className="input w-full pl-10 pr-4 bg-dark-800"
            />
            <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-dark-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <circle cx="11" cy="11" r="8" strokeWidth="2" />
              <path d="M21 21l-4.35-4.35" strokeWidth="2" />
            </svg>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Connection Status */}
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-dark-800">
            <span className={cn(
              'w-2 h-2 rounded-full',
              systemStatus.isConnected ? 'bg-accent-green' : 'bg-accent-red'
            )} />
            <span className="text-xs font-medium text-dark-300">
              {systemStatus.isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>

          {/* Notifications */}
          <div className="relative">
            <button
              onClick={() => setShowNotifications(!showNotifications)}
              className={cn(
                'relative p-2 rounded-lg hover:bg-dark-800 text-dark-400 hover:text-dark-100 transition-colors',
                unreadCount > 0 && 'text-accent-yellow'
              )}
              aria-label="Notifications"
            >
              <Bell className="w-5 h-5" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-5 h-5 rounded-full bg-accent-red text-xs font-bold flex items-center justify-center text-white">
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </button>

            {showNotifications && (
              <div className="absolute right-0 top-full mt-2 w-80 bg-dark-900 border border-dark-700 rounded-lg shadow-xl py-2 z-50 animate-slide-in">
                <div className="px-4 py-2 border-b border-dark-700 flex items-center justify-between">
                  <h3 className="font-semibold text-dark-100">Notifications</h3>
                  {notifications.length > 0 && (
                    <button
                      onClick={() => notifications.forEach(n => removeNotification(n.id))}
                      className="text-xs text-accent-cyan hover:underline"
                    >
                      Clear all
                    </button>
                  )}
                </div>
                {notifications.length === 0 ? (
                  <div className="px-4 py-8 text-center text-dark-500 text-sm">
                    No notifications
                  </div>
                ) : (
                  <div className="max-h-96 overflow-y-auto">
                    {notifications.slice(0, 10).map((notification) => (
                      <div
                        key={notification.id}
                        className="px-4 py-3 hover:bg-dark-800 border-b border-dark-800 last:border-0 flex items-start gap-3"
                      >
                        <div className={cn(
                          'w-2 h-2 rounded-full mt-2 flex-shrink-0',
                          notification.type === 'success' && 'bg-accent-green',
                          notification.type === 'error' && 'bg-accent-red',
                          notification.type === 'warning' && 'bg-accent-yellow',
                          notification.type === 'info' && 'bg-accent-cyan'
                        )} />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm text-dark-200">{notification.message}</p>
                          <p className="text-xs text-dark-500 mt-0.5">Just now</p>
                        </div>
                        <button
                          onClick={() => removeNotification(notification.id)}
                          className="text-dark-500 hover:text-dark-300 p-1"
                        >
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                          </svg>
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* User Menu */}
          <div className="relative">
            <button
              onClick={() => setShowUserMenu(!showUserMenu)}
              className="flex items-center gap-2 p-2 rounded-lg hover:bg-dark-800 transition-colors"
              aria-label="User menu"
            >
              <div className="w-8 h-8 rounded-full bg-accent-cyan/10 flex items-center justify-center">
                <User className="w-4 h-4 text-accent-cyan" />
              </div>
              <span className="hidden md:block text-sm font-medium text-dark-200">Trader</span>
              <ChevronDown className="w-4 h-4 text-dark-400" />
            </button>

            {showUserMenu && (
              <div className="absolute right-0 top-full mt-2 w-48 bg-dark-900 border border-dark-700 rounded-lg shadow-xl py-1 z-50 animate-slide-in">
                <div className="px-4 py-3 border-b border-dark-700">
                  <p className="text-sm font-medium text-dark-100">Trader</p>
                  <p className="text-xs text-dark-500">admin@trading.local</p>
                </div>
                <button className="w-full px-4 py-2 text-left text-sm text-dark-300 hover:bg-dark-800 flex items-center gap-2">
                  <Settings className="w-4 h-4" />
                  Settings
                </button>
                <hr className="my-1 border-dark-700" />
                <button className="w-full px-4 py-2 text-left text-sm text-accent-red hover:bg-dark-800 flex items-center gap-2">
                  <LogOut className="w-4 h-4" />
                  Logout
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  )
}