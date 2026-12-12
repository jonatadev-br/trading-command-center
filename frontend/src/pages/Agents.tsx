import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { useStore } from '../store/useStore'
import { cn, formatNumber, getStatusColor, getStatusBgColor } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Bot,
  Play,
  Pause,
  Stop,
  RotateCcw,
  Activity,
  TrendingUp,
  Target,
  Shield,
  Search,
  Filter,
  MoreVertical,
} from 'lucide-react'

interface Agent {
  agent_id: string
  name: string
  type: string
  status: string
  priority: number
  capabilities: string[]
  total_signals_generated: number
  signals_accepted: number
  signals_rejected: number
  total_pnl: number
  win_rate: number | null
  last_run_at: string | null
}

export function AgentsPage() {
  const { agents: storeAgents, setAgents, updateAgentStatus } = useStore()
  const [agents, setAgentsList] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')

  useEffect(() => {
    loadAgents()
    const interval = setInterval(loadAgents, 10000)
    return () => clearInterval(interval)
  }, [])

  const loadAgents = async () => {
    try {
      const data = await api.getAgents()
      const agentsList = Object.values(data).flat() as Agent[]
      setAgentsList(agentsList)
      setAgents(agentsList)
      setLoading(false)
    } catch (error) {
      console.error('Failed to load agents:', error)
      setLoading(false)
    }
  }

  const handleAction = async (agentId: string, action: 'start' | 'stop' | 'pause' | 'resume') => {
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
      loadAgents()
    } catch (error) {
      addNotification({ type: 'error', message: `Failed to ${action} agent` })
    }
  }

  const filteredAgents = agents.filter(agent => {
    const matchesSearch = agent.name.toLowerCase().includes(search.toLowerCase()) ||
      agent.type.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'all' || agent.status === statusFilter
    return matchesSearch && matchesStatus
  })

  const statusColors: Record<string, { bg: string; text: string; dot: string }> = {
    running: { bg: 'bg-accent-green/10', text: 'text-accent-green', dot: 'bg-accent-green' },
    stopped: { bg: 'bg-dark-400/10', text: 'text-dark-400', dot: 'bg-dark-400' },
    paused: { bg: 'bg-accent-yellow/10', text: 'text-accent-yellow', dot: 'bg-accent-yellow' },
    error: { bg: 'bg-accent-red/10', text: 'text-accent-red', dot: 'bg-accent-red' },
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="spinner" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Agents</h1>
          <p className="text-dark-400 text-sm">Monitor and control all trading agents</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search agents..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="input pl-10 w-64 bg-dark-800"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="select input bg-dark-800 w-40"
          >
            <option value="all">All Status</option>
            <option value="running">Running</option>
            <option value="stopped">Stopped</option>
            <option value="paused">Paused</option>
            <option value="error">Error</option>
          </select>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {filteredAgents.map((agent) => {
          const colors = statusColors[agent.status] || statusColors.stopped
          const isRunning = agent.status === 'running'
          const isPaused = agent.status === 'paused'
          const isStopped = agent.status === 'stopped'
          const isError = agent.status === 'error'

          return (
            <div key={agent.agent_id} className="card">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-accent-cyan/10 flex items-center justify-center">
                    <Bot className="w-5 h-5 text-accent-cyan" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-dark-100">{agent.name}</h3>
                    <p className="text-xs text-dark-500 font-mono">{agent.agent_id}</p>
                  </div>
                </div>
                <span className={cn(
                  'badge px-2 py-1 text-xs',
                  colors.bg, colors.text, `border ${colors.dot}/20`
                )}>
                  {agent.status.toUpperCase()}
                </span>
              </div>

              <div className="space-y-2 mb-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Type</span>
                  <span className="font-medium text-dark-100 capitalize">{agent.type.replace('_', ' ')}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Priority</span>
                  <span className="font-medium text-dark-100">{agent.priority}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Signals</span>
                  <span className="font-medium text-dark-100">{agent.total_signals_generated}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Accepted / Rejected</span>
                  <span className="font-medium text-dark-100">
                    {agent.signals_accepted} / {agent.signals_rejected}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Total P&L</span>
                  <span className={cn('font-medium font-mono', agent.total_pnl >= 0 ? 'text-accent-green' : 'text-accent-red')}>
                    {agent.total_pnl >= 0 ? '+' : ''}{formatCurrency(agent.total_pnl)}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Win Rate</span>
                  <span className="font-medium text-dark-100">
                    {agent.win_rate !== null ? formatPercent(agent.win_rate) : 'N/A'}
                  </span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-dark-400">Last Run</span>
                  <span className="font-medium text-dark-100">
                    {agent.last_run_at ? formatRelativeTime(agent.last_run_at) : 'Never'}
                  </span>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {isStopped && (
                  <button
                    onClick={() => handleAction(agent.agent_id, 'start')}
                    className="btn btn-primary text-xs flex-1 min-w-[80px]"
                  >
                    <Play className="w-3 h-3 mr-1" /> Start
                  </button>
                )}
                {isRunning && (
                  <>
                    <button
                      onClick={() => handleAction(agent.agent_id, 'pause')}
                      className="btn btn-secondary text-xs flex-1 min-w-[80px]"
                    >
                      <Pause className="w-3 h-3 mr-1" /> Pause
                    </button>
                    <button
                      onClick={() => handleAction(agent.agent_id, 'stop')}
                      className="btn btn-danger text-xs flex-1 min-w-[80px]"
                    >
                      <Stop className="w-3 h-3 mr-1" /> Stop
                    </button>
                  </>
                )}
                {isPaused && (
                  <button
                    onClick={() => handleAction(agent.agent_id, 'resume')}
                    className="btn btn-primary text-xs flex-1 min-w-[80px]"
                  >
                    <RotateCcw className="w-3 h-3 mr-1" /> Resume
                  </button>
                )}
                {isError && (
                  <button
                    onClick={() => handleAction(agent.agent_id, 'start')}
                    className="btn btn-danger text-xs flex-1 min-w-[80px]"
                  >
                    <RotateCcw className="w-3 h-3 mr-1" /> Restart
                  </button>
                )}
              </div>
            </div>
          )
        })}
      </div>

      {filteredAgents.length === 0 && (
        <div className="card text-center py-12">
          <Bot className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-dark-300 mb-2">No agents found</h3>
          <p className="text-dark-500">Try adjusting your search or filter criteria</p>
        </div>
      )}
    </div>
  )
}

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffSecs = Math.floor(diffMs / 1000)
  const diffMins = Math.floor(diffSecs / 60)
  const diffHours = Math.floor(diffMins / 60)
  const diffDays = Math.floor(diffHours / 24)

  if (diffSecs < 60) return 'just now'
  if (diffMins < 60) return `${diffMins}m ago`
  if (diffHours < 24) return `${diffHours}h ago`
  if (diffDays < 7) return `${diffDays}d ago`
  return date.toLocaleDateString()
}

function formatCurrency(num: number, currency: string = 'USD', decimals: number = 2): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num)
}

function formatPercent(num: number, decimals: number = 2): string {
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(decimals)}%`
}