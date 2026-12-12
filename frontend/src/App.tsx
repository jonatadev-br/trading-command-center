import React, { useState, useEffect } from 'react'
import { Routes, Route, Navigate, Outlet } from 'react-router-dom'
import { Sidebar } from './components/Sidebar'
import { Header } from './components/Header'
import { Dashboard } from './pages/Dashboard'
import { AgentsPage } from './pages/Agents'
import { MarketsPage } from './pages/Markets'
import { StrategiesPage } from './pages/Strategies'
import { BacktestingPage } from './pages/Backtesting'
import { PaperTradingPage } from './pages/PaperTrading'
import { PortfolioPage } from './pages/Portfolio'
import { RiskPage } from './pages/Risk'
import { TradeHistoryPage } from './pages/TradeHistory'
import { ReportsPage } from './pages/Reports'
import { DataSourcesPage } from './pages/DataSources'
import { SystemLogsPage } from './pages/SystemLogs'
import { SettingsPage } from './pages/Settings'
import { useWebSocket } from './hooks/useWebSocket'
import { useStore } from './store/useStore'

const pages = [
  { path: '/', label: 'Command Center', icon: 'LayoutDashboard' },
  { path: '/agents', label: 'Agents', icon: 'Bot' },
  { path: '/markets', label: 'Markets', icon: 'Globe' },
  { path: '/strategies', label: 'Strategies', icon: 'Zap' },
  { path: '/backtesting', label: 'Backtesting Lab', icon: 'FlaskConical' },
  { path: '/paper-trading', label: 'Paper Trading', icon: 'CreditCard' },
  { path: '/portfolio', label: 'Portfolio', icon: 'Briefcase' },
  { path: '/risk', label: 'Risk Management', icon: 'Shield' },
  { path: '/trade-history', label: 'Trade History', icon: 'History' },
  { path: '/reports', label: 'Reports', icon: 'FileText' },
  { path: '/data-sources', label: 'Data Sources', icon: 'Database' },
  { path: '/system-logs', label: 'System Logs', icon: 'Terminal' },
  { path: '/settings', label: 'Settings', icon: 'Settings' },
] as const

function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)

  return (
    <div className="min-h-screen bg-dark-950 flex">
      <Sidebar
        pages={pages}
        open={sidebarOpen}
        collapsed={sidebarCollapsed}
        onToggle={setSidebarOpen}
        onCollapse={setSidebarCollapsed}
      />
      <div className="main-content flex flex-col min-w-0">
        <Header
          sidebarOpen={sidebarOpen}
          onToggleSidebar={setSidebarOpen}
          sidebarCollapsed={sidebarCollapsed}
          onToggleCollapse={setSidebarCollapsed}
        />
        <main className="flex-1 p-4 md:p-6 overflow-auto">
          <Outlet />
        </main>
      </div>
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}
    </div>
  )
}

function App() {
  const { isConnected } = useWebSocket()
  const { setSystemStatus } = useStore()

  useEffect(() => {
    setSystemStatus({ isConnected })
  }, [isConnected, setSystemStatus])

  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="agents" element={<AgentsPage />} />
        <Route path="markets" element={<MarketsPage />} />
        <Route path="strategies" element={<StrategiesPage />} />
        <Route path="backtesting" element={<BacktestingPage />} />
        <Route path="paper-trading" element={<PaperTradingPage />} />
        <Route path="portfolio" element={<PortfolioPage />} />
        <Route path="risk" element={<RiskPage />} />
        <Route path="trade-history" element={<TradeHistoryPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="data-sources" element={<DataSourcesPage />} />
        <Route path="system-logs" element={<SystemLogsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default App