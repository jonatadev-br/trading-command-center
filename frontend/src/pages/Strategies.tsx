import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { cn, formatNumber, formatCurrency, formatPercent } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Zap,
  Plus,
  Search,
  Filter,
  Edit,
  Copy,
  Trash2,
  Play,
  Pause,
  BarChart2,
  FlaskConical,
  Settings,
  ChevronDown,
} from 'lucide-react'

interface Strategy {
  id: number
  name: string
  display_name: string
  type: string
  status: string
  total_return: number | null
  sharpe_ratio: number | null
  max_drawdown: number | null
  win_rate: number | null
  profit_factor: number | null
  expectancy: number | null
  total_trades: number
}

export function StrategiesPage() {
  const [strategies, setStrategies] = useState<Strategy[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [showCreateModal, setShowCreateModal] = useState(false)

  useEffect(() => {
    loadStrategies()
  }, [])

  const loadStrategies = async () => {
    try {
      const data = await api.getStrategies()
      setStrategies(data)
      setLoading(false)
    } catch (error) {
      console.error('Failed to load strategies:', error)
      setLoading(false)
    }
  }

  const handleCreate = async (strategyData: any) => {
    try {
      await api.createStrategy(strategyData)
      addNotification({ type: 'success', message: 'Strategy created successfully' })
      setShowCreateModal(false)
      loadStrategies()
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to create strategy' })
    }
  }

  const filteredStrategies = strategies.filter(s => {
    const matchesSearch = s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.display_name.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'all' || s.status === statusFilter
    return matchesSearch && matchesStatus
  })

  const statusColors: Record<string, string> = {
    draft: 'badge-neutral',
    testing: 'badge-info',
    validated: 'badge-success',
    active: 'badge-success',
    paused: 'badge-warning',
    archived: 'badge-neutral',
    failed: 'badge-danger',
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
          <h1 className="text-2xl font-bold text-dark-100">Strategies</h1>
          <p className="text-dark-400 text-sm">Manage and analyze trading strategies</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
            <input
              type="text"
              placeholder="Search strategies..."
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
            <option value="draft">Draft</option>
            <option value="testing">Testing</option>
            <option value="validated">Validated</option>
            <option value="active">Active</option>
            <option value="paused">Paused</option>
            <option value="archived">Archived</option>
          </select>
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> New Strategy
          </button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {filteredStrategies.map((strategy) => (
          <div key={strategy.id} className="card">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h3 className="font-semibold text-dark-100">{strategy.display_name}</h3>
                <p className="text-xs text-dark-500 font-mono">{strategy.name}</p>
              </div>
              <span className={cn('badge', statusColors[strategy.status] || 'badge-neutral')}>
                {strategy.status.toUpperCase()}
              </span>
            </div>

            <div className="space-y-2 mb-4">
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Type</span>
                <span className="font-medium text-dark-100 capitalize">{strategy.type.replace('_', ' ')}</span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Total Return</span>
                <span className={cn('font-medium font-mono', strategy.total_return !== null && strategy.total_return! >= 0 ? 'text-accent-green' : 'text-accent-red')}>
                  {strategy.total_return !== null ? formatPercent(strategy.total_return) : 'N/A'}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Sharpe</span>
                <span className="font-medium font-mono text-dark-100">
                  {strategy.sharpe_ratio !== null ? strategy.sharpe_ratio.toFixed(2) : 'N/A'}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Max DD</span>
                <span className="font-medium font-mono text-accent-red">
                  {strategy.max_drawdown !== null ? formatPercent(strategy.max_drawdown) : 'N/A'}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Win Rate</span>
                <span className="font-medium text-dark-100">
                  {strategy.win_rate !== null ? formatPercent(strategy.win_rate) : 'N/A'}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Profit Factor</span>
                <span className="font-medium text-dark-100">
                  {strategy.profit_factor !== null ? strategy.profit_factor.toFixed(2) : 'N/A'}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-dark-400">Trades</span>
                <span className="font-medium text-dark-100">{strategy.total_trades}</span>
              </div>
            </div>

            <div className="flex gap-2">
              <button className="btn btn-secondary btn-sm flex-1" title="Edit">
                <Edit className="w-4 h-4" />
              </button>
              <button className="btn btn-secondary btn-sm flex-1" title="Clone">
                <Copy className="w-4 h-4" />
              </button>
              <button className="btn btn-secondary btn-sm flex-1" title="Backtest">
                <FlaskConical className="w-4 h-4" />
              </button>
              <button className="btn btn-danger btn-sm flex-1" title="Delete">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {filteredStrategies.length === 0 && (
        <div className="card text-center py-12">
          <Zap className="w-12 h-12 text-dark-600 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-dark-300 mb-2">No strategies found</h3>
          <p className="text-dark-500 mb-4">Create your first trading strategy</p>
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> Create Strategy
          </button>
        </div>
      )}

      {/* Create Strategy Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Create Strategy</h2>
              <button onClick={() => setShowCreateModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <CreateStrategyForm onSubmit={handleCreate} onClose={() => setShowCreateModal(false)} />
          </div>
        </div>
      )}
    </div>
  )
}

function CreateStrategyForm({ onSubmit, onClose }: { onSubmit: (data: any) => void; onClose: () => void }) {
  const [formData, setFormData] = useState({
    name: '',
    display_name: '',
    description: '',
    strategy_type: 'algorithmic',
    asset_classes: [] as string[],
    timeframes: [] as string[],
    default_parameters: {} as Record<string, any>,
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit(formData)
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Name (ID)</label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          className="input"
          placeholder="my_strategy"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Display Name</label>
        <input
          type="text"
          value={formData.display_name}
          onChange={(e) => setFormData({ ...formData, display_name: e.target.value })}
          className="input"
          placeholder="My Strategy"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Description</label>
        <textarea
          value={formData.description}
          onChange={(e) => setFormData({ ...formData, description: e.target.value })}
          className="input min-h-[80px] resize-y"
          placeholder="Strategy description..."
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Strategy Type</label>
        <select
          value={formData.strategy_type}
          onChange={(e) => setFormData({ ...formData, strategy_type: e.target.value })}
          className="select input"
        >
          <option value="trend_following">Trend Following</option>
          <option value="mean_reversion">Mean Reversion</option>
          <option value="breakout">Breakout</option>
          <option value="momentum">Momentum</option>
          <option value="algorithmic">Algorithmic</option>
          <option value="ml_based">ML Based</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Asset Classes</label>
        <div className="flex flex-wrap gap-2">
          {['forex', 'metals', 'indices', 'stocks', 'crypto', 'futures'].map(ac => (
            <label key={ac} className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={formData.asset_classes.includes(ac)}
                onChange={(e) => setFormData({
                  ...formData,
                  asset_classes: e.target.checked
                    ? [...formData.asset_classes, ac]
                    : formData.asset_classes.filter(a => a !== ac)
                })}
                className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
              />
              <span className="text-sm text-dark-300 capitalize">{ac}</span>
            </label>
          ))}
        </div>
      </div>
      <div className="flex gap-3 pt-4">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">
          Cancel
        </button>
        <button type="submit" className="btn btn-primary flex-1">
          Create Strategy
        </button>
      </div>
    </form>
  )
}