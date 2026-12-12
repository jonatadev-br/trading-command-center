import React, { useEffect } from 'react'
import { cn, formatCurrency, formatNumber, formatPercent, getPnlColor, getPnlBgColor, timeAgo } from '../lib/utils'
import { api } from '../lib/api'
import { useStore } from '../store/useStore'
import {
  TrendingUp,
  TrendingDown,
  DollarSign,
  Wallet,
  Activity,
  AlertTriangle,
  Bot,
  Zap,
  Globe,
  Shield,
  Target,
  BarChart2,
  Clock,
  RefreshCw,
} from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Area } from 'recharts'

interface StatCardProps {
  title: string
  value: string
  change?: string
  changePositive?: boolean
  icon: React.ReactNode
  color: string
  bgColor: string
}

function StatCard({ title, value, change, changePositive, icon, color, bgColor }: StatCardProps) {
  return (
    <div className="card">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">{title}</p>
          <p className="text-2xl md:text-3xl font-bold font-mono text-dark-100 mt-1">{value}</p>
          {change && (
            <p className={cn('text-xs font-medium mt-1', changePositive ? 'text-accent-green' : 'text-accent-red')}>
              {change}
            </p>
          )}
        </div>
        <div className={cn('p-3 rounded-xl', bgColor)}>
          {icon}
        </div>
      </div>
    </div>
  )
}

interface AgentStatusCardProps {
  agent: any
  onAction: (agentId: string, action: 'start' | 'stop' | 'pause' | 'resume') => void
}

function AgentStatusCard({ agent, onAction }: AgentStatusCardProps) {
  const statusColors: Record<string, string> = {
    running: 'bg-accent-green/10 text-accent-green border-accent-green/20',
    stopped: 'bg-dark-400/10 text-dark-400 border-dark-400/20',
    paused: 'bg-accent-yellow/10 text-accent-yellow border-accent-yellow/20',
    error: 'bg-accent-red/10 text-accent-red border-accent-red/20',
  }

  const status = agent.status || 'stopped'

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Bot className="w-5 h-5 text-accent-cyan" />
          <span className="font-medium text-dark-100">{agent.name}</span>
          <span className={cn('badge', statusColors[status])}>{status}</span>
        </div>
        <span className="text-xs text-dark-500">Priority: {agent.priority}</span>
      </div>
      <div className="flex items-center gap-4 text-sm text-dark-400 mb-3">
        <span>{agent.capabilities?.join(', ') || 'N/A'}</span>
      </div>
      <div className="flex gap-2">
        {status === 'stopped' && (
          <button
            onClick={() => onAction(agent.agent_id, 'start')}
            className="btn btn-primary text-xs flex-1"
          >
            Start
          </button>
        )}
        {status === 'running' && (
          <>
            <button
              onClick={() => onAction(agent.agent_id, 'pause')}
              className="btn btn-secondary text-xs flex-1"
            >
              Pause
            </button>
            <button
              onClick={() => onAction(agent.agent_id, 'stop')}
              className="btn btn-danger text-xs flex-1"
            >
              Stop
            </button>
          </>
        )}
        {status === 'paused' && (
          <button
            onClick={() => onAction(agent.agent_id, 'resume')}
            className="btn btn-primary text-xs flex-1"
          >
            Resume
          </button>
        )}
      </div>
    </div>
  )
}

export function Dashboard() {
  const { dashboardSummary, setDashboardSummary, agents, setAgents, addNotification } = useStore()
  const [loading, setLoading] = React.useState(true)
  const [equityData, setEquityData] = React.useState<any[]>([])
  const [selectedAccount, setSelectedAccount] = React.useState<number | null>(null)

  useEffect(() => {
    loadDashboardData()
    const interval = setInterval(loadDashboardData, 30000)
    return () => clearInterval(interval)
  }, [])

  const loadDashboardData = async () => {
    try {
      const [summary, agentsData] = await Promise.all([
        api.getDashboardSummary(),
        api.getAgents(),
      ])
      setDashboardSummary(summary)
      setAgents(agentsData || [])
      setLoading(false)

      // Load equity curve for first account
      if (summary?.activeAccounts > 0) {
        // Would need account ID from accounts list
      }
    } catch (error) {
      console.error('Failed to load dashboard:', error)
      setLoading(false)
    }
  }

  const loadEquityCurve = async (accountId: number) => {
    try {
      const data = await api.getEquityCurve(accountId, 30)
      setEquityData(data)
    } catch (error) {
      console.error('Failed to load equity curve:', error)
    }
  }

  const handleAgentAction = async (agentId: string, action: 'start' | 'stop' | 'pause' | 'resume') => {
    try {
      switch (action) {
        case 'start':
          await api.startAgent(agentId)
          break
        case 'stop':
          await api.stopAgent(agentId)
          break
        case 'pause':
          await api.pauseAgent(agentId)
          break
        case 'resume':
          await api.resumeAgent(agentId)
          break
      }
      addNotification({ type: 'success', message: `Agent ${action}ed successfully` })
      loadDashboardData()
    } catch (error) {
      addNotification({ type: 'error', message: `Failed to ${action} agent` })
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner" />
      </div>
    )
  }

  const stats = [
    {
      title: 'Total Equity',
      value: formatCurrency(dashboardSummary?.totalEquity || 0),
      change: formatPercent(((dashboardSummary?.totalEquity || 0) - (dashboardSummary?.totalBalance || 0)) / (dashboardSummary?.totalBalance || 1) * 100),
      changePositive: (dashboardSummary?.totalEquity || 0) >= (dashboardSummary?.totalBalance || 0),
      icon: <Wallet className="w-6 h-6" />,
      color: 'text-accent-cyan',
      bgColor: 'bg-accent-cyan/10',
    },
    {
      title: 'Total P&L',
      value: formatCurrency(dashboardSummary?.totalPnl || 0),
      change: formatPercent((dashboardSummary?.totalPnl || 0) / (dashboardSummary?.totalBalance || 1) * 100),
      changePositive: (dashboardSummary?.totalPnl || 0) >= 0,
      icon: <DollarSign className="w-6 h-6" />,
      color: (dashboardSummary?.totalPnl || 0) >= 0 ? 'text-accent-green' : 'text-accent-red',
      bgColor: (dashboardSummary?.totalPnl || 0) >= 0 ? 'bg-accent-green/10' : 'bg-accent-red/10',
    },
    {
      title: 'Open Positions',
      value: String(dashboardSummary?.openPositions || 0),
      icon: <Activity className="w-6 h-6" />,
      color: 'text-accent-yellow',
      bgColor: 'bg-accent-yellow/10',
    },
    {
      title: 'Max Drawdown',
      value: formatCurrency(dashboardSummary?.totalDrawdown || 0),
      change: formatPercent((dashboardSummary?.totalDrawdown || 0) / (dashboardSummary?.totalEquity || 1) * 100),
      changePositive: false,
      icon: <TrendingDown className="w-6 h-6" />,
      color: 'text-accent-red',
      bgColor: 'bg-accent-red/10',
    },
    {
      title: 'Active Agents',
      value: `${dashboardSummary?.activeAgents || 0}/${dashboardSummary?.totalAgents || 0}`,
      icon: <Bot className="w-6 h-6" />,
      color: 'text-accent-green',
      bgColor: 'bg-accent-green/10',
    },
    {
      title: 'Kill Switch',
      value: dashboardSummary?.killSwitchActive ? 'ACTIVE' : 'ARMED',
      change: dashboardSummary?.killSwitchActive ? 'Emergency stop engaged' : 'System normal',
      changePositive: !dashboardSummary?.killSwitchActive,
      icon: <Shield className="w-6 h-6" />,
      color: dashboardSummary?.killSwitchActive ? 'text-accent-red' : 'text-accent-green',
      bgColor: dashboardSummary?.killSwitchActive ? 'bg-accent-red/10' : 'bg-accent-green/10',
    },
  ]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Command Center</h1>
          <p className="text-dark-400 text-sm">Multi-agent trading system overview</p>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn btn-secondary btn-sm" onClick={loadDashboardData}>
            <RefreshCw className="w-4 h-4 mr-1" /> Refresh
          </button>
          <button className="btn btn-primary btn-sm">
            <Zap className="w-4 h-4 mr-1" /> Quick Trade
          </button>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="dashboard-grid">
        {stats.map((stat, i) => (
          <StatCard key={i} {...stat} className="col-span-12 md:col-span-6 lg:col-span-4 xl:col-span-2" />
        ))}
      </div>

      {/* Main Content Grid */}
      <div className="dashboard-grid">
        {/* Equity Curve */}
        <div className="col-span-12 lg:col-span-8 card">
          <div className="card-header">
            <h2 className="card-title">Equity Curve (30 Days)</h2>
            <div className="flex items-center gap-2">
              <select
                className="select input bg-dark-800 text-dark-100 text-sm py-1 px-2"
                onChange={(e) => loadEquityCurve(parseInt(e.target.value))}
              >
                <option value="">Select Account</option>
              </select>
              <Clock className="w-4 h-4 text-dark-400" />
              <span className="text-xs text-dark-500">30D</span>
            </div>
          </div>
          <div className="h-72">
            {equityData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={equityData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                  <defs>
                    <linearGradient id="equityGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00ffc8" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#00ffc8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                  <XAxis
                    dataKey="timestamp"
                    tickFormatter={(value) => new Date(value).toLocaleDateString()}
                    tick={{ fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                    axisLine={{ stroke: '#1e293b' }}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(value) => formatCurrency(value, 'USD', 0)}
                    tick={{ fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                    axisLine={{ stroke: '#1e293b' }}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#1e293b',
                      border: '1px solid #334155',
                      borderRadius: '8px',
                    }}
                    labelFormatter={(value) => new Date(value).toLocaleString()}
                    formatter={(value: number) => [formatCurrency(value), 'Equity']}
                  />
                  <Area
                    type="monotone"
                    dataKey="equity"
                    stroke="#00ffc8"
                    strokeWidth={2}
                    fillOpacity={1}
                    fill="url(#equityGradient)"
                    dot={false}
                    activeDot={{ r: 4, fill: '#00ffc8' }}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-full text-dark-500">
                Select an account to view equity curve
              </div>
            )}
          </div>
        </div>

        {/* Agent Status */}
        <div className="col-span-12 lg:col-span-4 card">
          <div className="card-header">
            <h2 className="card-title">Agent Status</h2>
            <Target className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {agents.length === 0 ? (
              <div className="text-center py-8 text-dark-500 text-sm">No agents registered</div>
            ) : (
              agents.map((agent) => (
                <AgentStatusCard key={agent.agent_id} agent={agent} onAction={handleAgentAction} />
              ))
            )}
          </div>
        </div>

        {/* Quick Stats */}
        <div className="col-span-12 lg:col-span-4 card">
          <div className="card-header">
            <h2 className="card-title">Quick Stats</h2>
            <BarChart2 className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="space-y-4">
            <div>
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-1">Win Rate</p>
              <p className="text-3xl font-bold font-mono text-accent-green">--%</p>
            </div>
            <div>
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-1">Profit Factor</p>
              <p className="text-3xl font-bold font-mono text-accent-cyan">--</p>
            </div>
            <div>
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-1">Sharpe Ratio</p>
              <p className="text-3xl font-bold font-mono text-accent-yellow">--</p>
            </div>
            <div>
              <p className="text-xs text-dark-400 uppercase tracking-wider mb-1">Expectancy</p>
              <p className="text-3xl font-bold font-mono text-accent-cyan">$--</p>
            </div>
          </div>
        </div>

        {/* Recent Trades */}
        <div className="col-span-12 lg:col-span-8 card">
          <div className="card-header">
            <h2 className="card-title">Recent Trades</h2>
            <History className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="table-container max-h-64 overflow-y-auto">
            <table>
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Symbol</th>
                  <th>Side</th>
                  <th>Qty</th>
                  <th>Price</th>
                  <th>P&L</th>
                </tr>
              </thead>
              <tbody>
                {dashboardSummary?.recentTrades?.slice(0, 10).map((trade: any, i: number) => (
                  <tr key={i}>
                    <td className="text-xs text-dark-400 font-mono">{timeAgo(trade.time)}</td>
                    <td className="text-sm font-medium font-mono">{trade.symbol}</td>
                    <td className={cn('text-sm font-medium', getSideColor(trade.side))}>
                      {trade.side.toUpperCase()}
                    </td>
                    <td className="text-sm font-mono">{formatNumber(trade.quantity)}</td>
                    <td className="text-sm font-mono">{formatCurrency(trade.price, 'USD', 5)}</td>
                    <td className={cn('text-sm font-medium font-mono', getPnlColor(trade.pnl))}>
                      {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}