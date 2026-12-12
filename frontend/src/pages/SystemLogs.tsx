import React, { useEffect, useState } from 'react'
import { cn, timeAgo } from '../lib/utils'
import {
  Terminal,
  Search,
  Filter,
  Download,
  RefreshCw,
  AlertCircle,
  CheckCircle,
  Info,
  AlertTriangle,
  X,
  ChevronDown,
  Server,
  Database,
  Shield,
  Bot,
  Zap,
  Globe,
  CreditCard,
  Briefcase,
  History,
  FileText,
  Settings,
  Wifi,
} from 'lucide-react'

interface LogEntry {
  id: number
  timestamp: string
  level: string
  message: string
  context: Record<string, any> | null
  source: string
  source_id: string | null
}

export function SystemLogsPage() {
  const [logs, setLogs] = useState<LogEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [levelFilter, setLevelFilter] = useState<string>('all')
  const [sourceFilter, setSourceFilter] = useState<string>('all')
  const [page, setPage] = useState(1)
  const pageSize = 100
  const [autoRefresh, setAutoRefresh] = useState(true)
  const [expandedLog, setExpandedLog] = useState<number | null>(null)

  useEffect(() => {
    loadLogs()
    if (autoRefresh) {
      const interval = setInterval(loadLogs, 5000)
      return () => clearInterval(interval)
    }
  }, [autoRefresh])

  const loadLogs = async () => {
    try {
      // Mock logs
      const levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
      const sources = [
        { name: 'master_supervisor', icon: Shield },
        { name: 'trend_analyst', icon: TrendingUp },
        { name: 'momentum_analyst', icon: Zap },
        { name: 'mean_reversion_strategist', icon: TrendingDown },
        { name: 'breakout_strategist', icon: Zap },
        { name: 'volatility_volume_analyst', icon: Activity },
        { name: 'risk_manager', icon: Shield },
        { name: 'trade_execution_simulator', icon: Send },
        { name: 'auditor', icon: FileText },
        { name: 'performance_analyst', icon: BarChart2 },
        { name: 'data_ingestion', icon: Database },
        { name: 'paper_trading_engine', icon: CreditCard },
        { name: 'backtest_engine', icon: FlaskConical },
        { name: 'risk_engine', icon: Shield },
        { name: 'api_server', icon: Server },
        { name: 'websocket', icon: Wifi },
      ]

      const mockLogs: LogEntry[] = Array.from({ length: 500 }, (_, i) => {
        const level = levels[Math.floor(Math.random() * levels.length)]
        const source = sources[Math.floor(Math.random() * sources.length)]
        const messages = {
          DEBUG: ['Processing market data', 'Calculating indicators', 'Checking cache', 'Updating position'],
          INFO: ['Agent started', 'Signal generated', 'Order filled', 'Position opened', 'Risk check passed', 'Backtest completed'],
          WARNING: ['High volatility detected', 'Margin level low', 'Rate limit approaching', 'Position near stop loss', 'Data gap detected'],
          ERROR: ['Failed to fetch data', 'Order rejected', 'Risk limit exceeded', 'Connection lost', 'Invalid signal'],
          CRITICAL: ['Kill switch activated', 'Margin call', 'Account suspended', 'System error'],
        }
        const message = messages[level as keyof typeof messages][Math.floor(Math.random() * 4)]

        return {
          id: i + 1,
          timestamp: new Date(Date.now() - Math.random() * 24 * 60 * 60 * 1000).toISOString(),
          level,
          message,
          context: Math.random() > 0.5 ? { symbol: 'EURUSD', value: Math.random() } : null,
          source: source.name,
          source_id: `AGENT_${String(Math.floor(Math.random() * 10) + 1).padStart(2, '0')}`,
        }
      })

      setLogs(mockLogs.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()))
      setLoading(false)
    } catch (error) {
      console.error('Failed to load logs:', error)
      setLoading(false)
    }
  }

  const filteredLogs = logs.filter(log => {
    const matchesSearch = log.message.toLowerCase().includes(search.toLowerCase()) ||
      log.source.toLowerCase().includes(search.toLowerCase())
    const matchesLevel = levelFilter === 'all' || log.level === levelFilter
    const matchesSource = sourceFilter === 'all' || log.source === sourceFilter
    return matchesSearch && matchesLevel && matchesSource
  })

  const paginatedLogs = filteredLogs.slice((page - 1) * pageSize, page * pageSize)
  const totalPages = Math.ceil(filteredLogs.length / pageSize)

  const sources = [...new Set(logs.map(l => l.source))].sort()
  const levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']

  const levelColors: Record<string, string> = {
    DEBUG: 'text-dark-400 bg-dark-700',
    INFO: 'text-accent-cyan bg-accent-cyan/10',
    WARNING: 'text-accent-yellow bg-accent-yellow/10',
    ERROR: 'text-accent-red bg-accent-red/10',
    CRITICAL: 'text-accent-red bg-accent-red/20 font-bold',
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
          <h1 className="text-2xl font-bold text-dark-100">System Logs</h1>
          <p className="text-dark-400 text-sm">Real-time system and agent logs</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
            />
            <span className="text-sm text-dark-300">Auto-refresh (5s)</span>
          </label>
          <button className="btn btn-secondary" onClick={loadLogs} disabled={loading}>
            <RefreshCw className={cn('w-4 h-4 mr-2', loading && 'animate-spin')} />
            Refresh
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card p-4">
        <div className="flex flex-wrap gap-4">
          <div className="relative flex-1 min-w-[250px]">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search messages..."
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1) }}
              className="input pl-10 bg-dark-800"
            />
          </div>
          <select
            value={levelFilter}
            onChange={(e) => { setLevelFilter(e.target.value); setPage(1) }}
            className="select input bg-dark-800 w-36"
          >
            <option value="all">All Levels</option>
            {levels.map(l => <option key={l} value={l}>{l}</option>)}
          </select>
          <select
            value={sourceFilter}
            onChange={(e) => { setSourceFilter(e.target.value); setPage(1) }}
            className="select input bg-dark-800 w-48"
          >
            <option value="all">All Sources</option>
            {sources.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <div className="flex items-center gap-2">
            <span className="text-xs text-dark-500">
              Showing {paginatedLogs.length} of {filteredLogs.length} logs
            </span>
          </div>
        </div>
      </div>

      {/* Logs Table */}
      <div className="card overflow-hidden">
        <div className="table-container max-h-[70vh] overflow-y-auto">
          <table>
            <thead className="sticky top-0 bg-dark-800">
              <tr>
                <th className="w-32">Time</th>
                <th className="w-24">Level</th>
                <th className="w-40">Source</th>
                <th className="w-24">Agent</th>
                <th>Message</th>
                <th className="w-40">Context</th>
              </tr>
            </thead>
            <tbody>
              {paginatedLogs.map((log) => (
                <tr
                  key={log.id}
                  className={cn('hover:bg-dark-800 cursor-pointer', expandedLog === log.id && 'bg-dark-700')}
                  onClick={() => setExpandedLog(expandedLog === log.id ? null : log.id)}
                >
                  <td className="text-xs text-dark-400 font-mono whitespace-nowrap">
                    {timeAgo(log.timestamp)}
                  </td>
                  <td>
                    <span className={cn('badge px-2 py-1 text-xs font-mono', levelColors[log.level])}>
                      {log.level}
                    </span>
                  </td>
                  <td className="font-mono text-sm text-dark-300 max-w-[150px] truncate">
                    {log.source}
                  </td>
                  <td className="font-mono text-xs text-dark-400">
                    {log.source_id || '—'}
                  </td>
                  <td className={cn('text-sm', log.level === 'ERROR' || log.level === 'CRITICAL' ? 'font-medium' : '')}>
                    {log.message}
                  </td>
                  <td>
                    {log.context ? (
                      <button
                        onClick={(e) => { e.stopPropagation(); setExpandedLog(expandedLog === log.id ? null : log.id) }}
                        className="text-xs text-accent-cyan hover:underline flex items-center gap-1"
                      >
                        <Database className="w-3 h-3" />
                        View Context
                      </button>
                    ) : (
                      <span className="text-dark-500 text-xs">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Expanded Log Details */}
      {expandedLog && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-2xl max-h-[80vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Log Details</h2>
              <button onClick={() => setExpandedLog(null)} className="text-dark-400 hover:text-dark-100">
                <X className="w-6 h-6" />
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-dark-400">Timestamp</p>
                  <p className="font-mono text-dark-100">{new Date(logs.find(l => l.id === expandedLog)?.timestamp).toLocaleString()}</p>
                </div>
                <div>
                  <p className="text-dark-400">Level</p>
                  <p className={cn('font-mono', levelColors[logs.find(l => l.id === expandedLog)?.level || 'INFO'])}>{logs.find(l => l.id === expandedLog)?.level}</p>
                </div>
                <div>
                  <p className="text-dark-400">Source</p>
                  <p className="font-mono text-dark-100">{logs.find(l => l.id === expandedLog)?.source}</p>
                </div>
                <div>
                  <p className="text-dark-400">Agent</p>
                  <p className="font-mono text-dark-100">{logs.find(l => l.id === expandedLog)?.source_id || '—'}</p>
                </div>
              </div>
              <div>
                <p className="text-dark-400 text-sm mb-2">Message</p>
                <p className="text-dark-100 font-medium">{logs.find(l => l.id === expandedLog)?.message}</p>
              </div>
              {logs.find(l => l.id === expandedLog)?.context && (
                <div>
                  <p className="text-dark-400 text-sm mb-2">Context</p>
                  <pre className="bg-dark-950 border border-dark-700 rounded-lg p-4 text-xs text-dark-300 overflow-auto max-h-64">
                    {JSON.stringify(logs.find(l => l.id === expandedLog)?.context, null, 2)}
                  </pre>
                </div>
              )}
              <div className="pt-4 border-t border-dark-700 flex justify-end">
                <button onClick={() => setExpandedLog(null)} className="btn btn-primary">Close</button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            onClick={() => setPage(p => Math.max(1, p - 1))}
            disabled={page === 1}
            className="btn btn-secondary btn-sm"
          >
            <ChevronDown className="w-4 h-4 rotate-180" />
          </button>
          {Array.from({ length: Math.min(totalPages, 5) }, (_, i) => {
            let pageNum = i + 1
            if (totalPages > 5) {
              if (page <= 3) pageNum = i + 1
              else if (page >= totalPages - 2) pageNum = totalPages - 4 + i
              else pageNum = page - 2 + i
            }
            return (
              <button
                key={pageNum}
                onClick={() => setPage(pageNum)}
                className={cn(
                  'w-8 h-8 rounded-lg text-sm font-medium transition-colors',
                  page === pageNum
                    ? 'bg-accent-cyan text-dark-950'
                    : 'bg-dark-800 text-dark-300 hover:bg-dark-700'
                )}
              >
                {pageNum}
              </button>
            )
          })}
          <button
            onClick={() => setPage(p => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="btn btn-secondary btn-sm"
          >
            <ChevronDown className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  )
}