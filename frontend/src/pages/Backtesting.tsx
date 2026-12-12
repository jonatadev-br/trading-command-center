import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { cn, formatNumber, formatCurrency, formatPercent } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  FlaskConical,
  Plus,
  Search,
  Filter,
  Play,
  Pause,
  BarChart2,
  Settings,
  Clock,
  TrendingUp,
  Download,
  Eye,
  ChevronDown,
} from 'lucide-react'

interface Backtest {
  id: number
  name: string
  strategy_id: number
  status: string
  total_return: number | null
  annual_return: number | null
  sharpe_ratio: number | null
  max_drawdown: number | null
  total_trades: number
  winning_trades: number
  losing_trades: number
  win_rate: number | null
  profit_factor: number | null
  expectancy: number | null
  created_at: string
  started_at: string | null
  completed_at: string | null
}

export function BacktestingPage() {
  const [backtests, setBacktests] = useState<Backtest[]>([])
  const [strategies, setStrategies] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [selectedBacktest, setSelectedBacktest] = useState<Backtest | null>(null)
  const [showResultsModal, setShowResultsModal] = useState(false)

  useEffect(() => {
    loadBacktests()
    loadStrategies()
  }, [])

  const loadBacktests = async () => {
    try {
      const data = await api.getBacktests()
      setBacktests(data)
      setLoading(false)
    } catch (error) {
      console.error('Failed to load backtests:', error)
      setLoading(false)
    }
  }

  const loadStrategies = async () => {
    try {
      const data = await api.getStrategies()
      setStrategies(data)
    } catch (error) {
      console.error('Failed to load strategies:', error)
    }
  }

  const handleRun = async (backtestId: number) => {
    try {
      await api.runBacktest(backtestId)
      addNotification({ type: 'success', message: 'Backtest started' })
      loadBacktests()
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to start backtest' })
    }
  }

  const handleViewResults = async (backtest: Backtest) => {
    try {
      const data = await api.getBacktest(backtest.id)
      setSelectedBacktest(data)
      setShowResultsModal(true)
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to load results' })
    }
  }

  const filteredBacktests = backtests.filter(b => {
    const matchesSearch = b.name.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'all' || b.status === statusFilter
    return matchesSearch && matchesStatus
  })

  const statusColors: Record<string, string> = {
    pending: 'badge-neutral',
    queued: 'badge-info',
    running: 'badge-info',
    completed: 'badge-success',
    failed: 'badge-danger',
    cancelled: 'badge-neutral',
    validating: 'badge-warning',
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
          <h1 className="text-2xl font-bold text-dark-100">Backtesting Lab</h1>
          <p className="text-dark-400 text-sm">Test strategies against historical data</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search backtests..."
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
            <option value="pending">Pending</option>
            <option value="running">Running</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> New Backtest
          </button>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Strategy</th>
                <th>Status</th>
                <th className="text-right">Return</th>
                <th className="text-right">Sharpe</th>
                <th className="text-right">Max DD</th>
                <th className="text-right">Win Rate</th>
                <th className="text-right">Trades</th>
                <th className="text-right">Profit Factor</th>
                <th>Created</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredBacktests.map((bt) => (
                <tr key={bt.id} className="hover:bg-dark-800">
                  <td className="font-medium text-dark-100">{bt.name}</td>
                  <td className="text-dark-300 text-sm font-mono">Strategy #{bt.strategy_id}</td>
                  <td>
                    <span className={cn('badge', statusColors[bt.status] || 'badge-neutral')}>
                      {bt.status.toUpperCase()}
                    </span>
                  </td>
                  <td className="text-right font-mono">
                    {bt.total_return !== null ? formatPercent(bt.total_return) : 'N/A'}
                  </td>
                  <td className="text-right font-mono">
                    {bt.sharpe_ratio !== null ? bt.sharpe_ratio.toFixed(2) : 'N/A'}
                  </td>
                  <td className="text-right font-mono text-accent-red">
                    {bt.max_drawdown !== null ? formatPercent(bt.max_drawdown) : 'N/A'}
                  </td>
                  <td className="text-right font-mono">
                    {bt.win_rate !== null ? formatPercent(bt.win_rate) : 'N/A'}
                  </td>
                  <td className="text-right font-mono">{bt.total_trades}</td>
                  <td className="text-right font-mono">
                    {bt.profit_factor !== null ? bt.profit_factor.toFixed(2) : 'N/A'}
                  </td>
                  <td className="text-dark-400 text-sm">
                    {new Date(bt.created_at).toLocaleDateString()}
                  </td>
                  <td>
                    <div className="flex items-center gap-1">
                      {bt.status === 'pending' || bt.status === 'failed' ? (
                        <button
                          onClick={() => handleRun(bt.id)}
                          className="btn btn-primary btn-sm px-2 py-1"
                          title="Run"
                        >
                          <Play className="w-3 h-3" />
                        </button>
                      ) : bt.status === 'running' ? (
                        <button className="btn btn-secondary btn-sm px-2 py-1" disabled>
                          <Pause className="w-3 h-3" />
                        </button>
                      ) : (
                        <button
                          onClick={() => handleViewResults(bt)}
                          className="btn btn-secondary btn-sm px-2 py-1"
                          title="View Results"
                        >
                          <Eye className="w-3 h-3" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {filteredBacktests.length === 0 && (
        <div className="card text-center py-12">
          <FlaskConical className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-dark-300 mb-2">No backtests found</h3>
          <p className="text-dark-500 mb-4">Create your first backtest to test a strategy</p>
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> Create Backtest
          </button>
        </div>
      )}

      {/* Create Backtest Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Create Backtest</h2>
              <button onClick={() => setShowCreateModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <CreateBacktestForm
              strategies={strategies}
              onSubmit={(data) => {
                api.createBacktest(data).then(() => {
                  addNotification({ type: 'success', message: 'Backtest created' })
                  setShowCreateModal(false)
                  loadBacktests()
                }).catch(() => addNotification({ type: 'error', message: 'Failed to create backtest' }))
              }}
              onClose={() => setShowCreateModal(false)}
            />
          </div>
        </div>
      )}

      {/* Results Modal */}
      {showResultsModal && selectedBacktest && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-4xl max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Backtest Results: {selectedBacktest.name}</h2>
              <button onClick={() => setShowResultsModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <BacktestResultsModal backtest={selectedBacktest} onClose={() => setShowResultsModal(false)} />
          </div>
        </div>
      )}
    </div>
  )
}

function CreateBacktestForm({ strategies, onSubmit, onClose }: { strategies: any[]; onSubmit: (data: any) => void; onClose: () => void }) {
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    strategy_id: '',
    mode: 'simple',
    start_date: new Date(Date.now() - 365 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
    timeframe: '1h',
    symbols: [] as string[],
    initial_balance: 100000,
    base_currency: 'USD',
    spread_pips: 1,
    commission_per_lot: 5,
    slippage_pips: 0.5,
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit({
      ...formData,
      strategy_id: parseInt(formData.strategy_id),
      initial_balance: parseFloat(formData.initial_balance),
      spread_pips: parseFloat(formData.spread_pips),
      commission_per_lot: parseFloat(formData.commission_per_lot),
      slippage_pips: parseFloat(formData.slippage_pips),
      symbols: formData.symbols.split(',').map(s => s.trim()).filter(Boolean),
    })
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Name</label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          className="input"
          placeholder="My Backtest"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Description</label>
        <textarea
          value={formData.description}
          onChange={(e) => setFormData({ ...formData, description: e.target.value })}
          className="input min-h-[60px] resize-y"
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Strategy</label>
        <select
          value={formData.strategy_id}
          onChange={(e) => setFormData({ ...formData, strategy_id: e.target.value })}
          className="select input"
          required
        >
          <option value="">Select Strategy</option>
          {strategies.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Mode</label>
        <select
          value={formData.mode}
          onChange={(e) => setFormData({ ...formData, mode: e.target.value })}
          className="select input"
        >
          <option value="simple">Simple</option>
          <option value="walk_forward">Walk Forward</option>
          <option value="monte_carlo">Monte Carlo</option>
        </select>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Start Date</label>
          <input
            type="date"
            value={formData.start_date}
            onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
            className="input"
            required
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">End Date</label>
          <input
            type="date"
            value={formData.end_date}
            onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
            className="input"
            required
          />
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Timeframe</label>
        <select
          value={formData.timeframe}
          onChange={(e) => setFormData({ ...formData, timeframe: e.target.value })}
          className="select input"
        >
          <option value="1m">1 Minute</option>
          <option value="5m">5 Minutes</option>
          <option value="15m">15 Minutes</option>
          <option value="1h">1 Hour</option>
          <option value="4h">4 Hours</option>
          <option value="1d">1 Day</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Symbols (comma separated)</label>
        <input
          type="text"
          value={formData.symbols}
          onChange={(e) => setFormData({ ...formData, symbols: e.target.value })}
          className="input"
          placeholder="EURUSD,GBPUSD,XAUUSD"
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Initial Balance</label>
          <input
            type="number"
            value={formData.initial_balance}
            onChange={(e) => setFormData({ ...formData, initial_balance: e.target.value })}
            className="input"
            min="1000"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Base Currency</label>
          <input
            type="text"
            value={formData.base_currency}
            onChange={(e) => setFormData({ ...formData, base_currency: e.target.value })}
            className="input"
            maxLength={3}
          />
        </div>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Spread (pips)</label>
          <input
            type="number"
            step="0.1"
            value={formData.spread_pips}
            onChange={(e) => setFormData({ ...formData, spread_pips: e.target.value })}
            className="input"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Commission/Lot</label>
          <input
            type="number"
            step="0.1"
            value={formData.commission_per_lot}
            onChange={(e) => setFormData({ ...formData, commission_per_lot: e.target.value })}
            className="input"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Slippage (pips)</label>
          <input
            type="number"
            step="0.1"
            value={formData.slippage_pips}
            onChange={(e) => setFormData({ ...formData, slippage_pips: e.target.value })}
            className="input"
          />
        </div>
      </div>
      <div className="flex gap-3 pt-4 border-t border-dark-700">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">
          Cancel
        </button>
        <button type="submit" className="btn btn-primary flex-1">
          Create Backtest
        </button>
      </div>
    </form>
  )
}

function BacktestResultsModal({ backtest, onClose }: { backtest: any; onClose: () => void }) {
  return (
    <div className="p-6 space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Total Return</p>
          <p className={cn('text-2xl font-bold font-mono', backtest.total_return !== null && backtest.total_return! >= 0 ? 'text-accent-green' : 'text-accent-red')}>
            {backtest.total_return !== null ? formatPercent(backtest.total_return) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Sharpe Ratio</p>
          <p className="text-2xl font-bold font-mono text-dark-100">
            {backtest.sharpe_ratio !== null ? backtest.sharpe_ratio.toFixed(2) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Max Drawdown</p>
          <p className="text-2xl font-bold font-mono text-accent-red">
            {backtest.max_drawdown !== null ? formatPercent(backtest.max_drawdown) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Win Rate</p>
          <p className="text-2xl font-bold font-mono text-dark-100">
            {backtest.win_rate !== null ? formatPercent(backtest.win_rate) : 'N/A'}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Annual Return</p>
          <p className="text-2xl font-bold font-mono text-dark-100">
            {backtest.annual_return !== null ? formatPercent(backtest.annual_return) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Profit Factor</p>
          <p className="text-2xl font-bold font-mono text-dark-100">
            {backtest.profit_factor !== null ? backtest.profit_factor.toFixed(2) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Expectancy</p>
          <p className="text-2xl font-bold font-mono text-dark-100">
            {backtest.expectancy !== null ? formatCurrency(backtest.expectancy) : 'N/A'}
          </p>
        </div>
        <div className="card">
          <p className="text-xs text-dark-400 uppercase tracking-wider">Total Trades</p>
          <p className="text-2xl font-bold font-mono text-dark-100">{backtest.total_trades}</p>
        </div>
      </div>

      <div className="card">
        <h3 className="font-semibold text-dark-100 mb-4">Equity Curve</h3>
        <div className="h-64 flex items-center justify-center text-dark-500">
          Chart would be rendered here with Recharts
        </div>
      </div>

      <div className="flex gap-3 justify-end pt-4 border-t border-dark-700">
        <button onClick={onClose} className="btn btn-primary">
          Close
        </button>
      </div>
    </div>
  )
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