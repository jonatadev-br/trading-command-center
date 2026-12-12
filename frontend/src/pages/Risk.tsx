import React, { useEffect, useState } from 'react'
import { cn, formatCurrency, formatPercent, formatNumber } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  Shield,
  AlertTriangle,
  AlertCircle,
  CheckCircle,
  Plus,
  Search,
  Filter,
  Settings,
  TrendingUp,
  TrendingDown,
  DollarSign,
  Activity,
  Gauge,
  ChevronDown,
} from 'lucide-react'

interface RiskRule {
  id: number
  name: string
  display_name: string
  rule_type: string
  scope: string
  scope_id: number | null
  threshold_value: number | null
  violation_action: string
  is_active: boolean
  is_blocking: boolean
  priority: number
  trigger_count: number
}

interface RiskViolation {
  id: number
  rule_id: number
  rule_name: string
  severity: string
  current_value: number
  threshold_value: number
  excess_pct: number
  action_taken: string
  is_resolved: boolean
  created_at: string
  resolved_at: string | null
}

interface AccountRisk {
  account_id: number
  account_name: string
  balance: number
  equity: number
  drawdown: number
  drawdown_pct: number
  daily_pnl: number
  daily_pnl_pct: number
  open_positions: number
  margin_level: number | null
  exposure_pct: number
}

export function RiskPage() {
  const [rules, setRules] = useState<RiskRule[]>([])
  const [violations, setViolations] = useState<RiskViolation[]>([])
  const [accountRisk, setAccountRisk] = useState<AccountRisk[]>([])
  const [loading, setLoading] = useState(true)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [activeTab, setActiveTab] = useState<'rules' | 'violations' | 'accounts'>('rules')

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 30000)
    return () => clearInterval(interval)
  }, [])

  const loadData = async () => {
    try {
      // In real app, would fetch from API
      // For now, use mock data
      setRules([
        {
          id: 1,
          name: 'max_daily_loss',
          display_name: 'Max Daily Loss',
          rule_type: 'max_daily_loss',
          scope: 'global',
          scope_id: null,
          threshold_value: 2.0,
          violation_action: 'halt_account',
          is_active: true,
          is_blocking: true,
          priority: 1,
          trigger_count: 0,
        },
        {
          id: 2,
          name: 'max_drawdown',
          display_name: 'Max Drawdown',
          rule_type: 'max_drawdown',
          scope: 'global',
          scope_id: null,
          threshold_value: 10.0,
          violation_action: 'close_all_positions',
          is_active: true,
          is_blocking: true,
          priority: 2,
          trigger_count: 0,
        },
        {
          id: 3,
          name: 'max_risk_per_trade',
          display_name: 'Max Risk Per Trade',
          rule_type: 'max_risk_per_trade',
          scope: 'global',
          scope_id: null,
          threshold_value: 1.0,
          violation_action: 'reject_order',
          is_active: true,
          is_blocking: true,
          priority: 3,
          trigger_count: 0,
        },
        {
          id: 4,
          name: 'max_portfolio_exposure',
          display_name: 'Max Portfolio Exposure',
          rule_type: 'max_portfolio_exposure',
          scope: 'global',
          scope_id: null,
          threshold_value: 80.0,
          violation_action: 'reject_order',
          is_active: true,
          is_blocking: true,
          priority: 4,
          trigger_count: 0,
        },
        {
          id: 5,
          name: 'max_leverage',
          display_name: 'Max Leverage',
          rule_type: 'max_leverage',
          scope: 'global',
          scope_id: null,
          threshold_value: 10.0,
          violation_action: 'reduce_position',
          is_active: true,
          is_blocking: false,
          priority: 5,
          trigger_count: 0,
        },
        {
          id: 6,
          name: 'max_consecutive_losses',
          display_name: 'Max Consecutive Losses',
          rule_type: 'max_consecutive_losses',
          scope: 'global',
          scope_id: null,
          threshold_value: 5,
          violation_action: 'halt_strategy',
          is_active: true,
          is_blocking: true,
          priority: 6,
          trigger_count: 0,
        },
        {
          id: 7,
          name: 'max_correlated_positions',
          display_name: 'Max Correlated Positions',
          rule_type: 'max_correlated_positions',
          scope: 'global',
          scope_id: null,
          threshold_value: 3,
          violation_action: 'reject_order',
          is_active: true,
          is_blocking: true,
          priority: 7,
          trigger_count: 0,
        },
        {
          id: 8,
          name: 'margin_call',
          display_name: 'Margin Call Level',
          rule_type: 'margin_level',
          scope: 'global',
          scope_id: null,
          threshold_value: 100,
          violation_action: 'warn',
          is_active: true,
          is_blocking: false,
          priority: 8,
          trigger_count: 0,
        },
      ])

      setViolations([
        {
          id: 1,
          rule_id: 8,
          rule_name: 'Margin Call Level',
          severity: 'warning',
          current_value: 145,
          threshold_value: 100,
          excess_pct: 45,
          action_taken: 'warn',
          is_resolved: true,
          created_at: new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString(),
          resolved_at: new Date(Date.now() - 1 * 60 * 60 * 1000).toISOString(),
        },
      ])

      setAccountRisk([
        {
          account_id: 1,
          account_name: 'Main Paper Account',
          balance: 100000,
          equity: 102500,
          drawdown: 0,
          drawdown_pct: 0,
          daily_pnl: 2500,
          daily_pnl_pct: 2.5,
          open_positions: 3,
          margin_level: 345,
          exposure_pct: 45,
        },
        {
          account_id: 2,
          account_name: 'Test Account',
          balance: 50000,
          equity: 48500,
          drawdown: 1500,
          drawdown_pct: 3.0,
          daily_pnl: -500,
          daily_pnl_pct: -1.0,
          open_positions: 1,
          margin_level: 280,
          exposure_pct: 30,
        },
      ])

      setLoading(false)
    } catch (error) {
      console.error('Failed to load risk data:', error)
      setLoading(false)
    }
  }

  const handleCreateRule = async (ruleData: any) => {
    // In real app, would call API
    addNotification({ type: 'success', message: 'Risk rule created' })
    setShowCreateModal(false)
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
          <h1 className="text-2xl font-bold text-dark-100">Risk Management</h1>
          <p className="text-dark-400 text-sm">Monitor and configure risk limits</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> New Rule
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-dark-800 rounded-lg p-1 mb-6">
        {[
          { id: 'rules', label: 'Rules', icon: Shield },
          { id: 'violations', label: 'Violations', icon: AlertTriangle },
          { id: 'accounts', label: 'Account Risk', icon: Gauge },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={cn(
              'flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors',
              activeTab === tab.id
                ? 'bg-dark-900 text-accent-cyan'
                : 'text-dark-400 hover:text-dark-100'
            )}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Rules Tab */}
      {activeTab === 'rules' && (
        <div className="card overflow-hidden">
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Rule</th>
                  <th>Type</th>
                  <th>Scope</th>
                  <th>Threshold</th>
                  <th>Action</th>
                  <th>Status</th>
                  <th>Blocking</th>
                  <th>Priority</th>
                  <th>Triggers</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {rules.map((rule) => (
                  <tr key={rule.id} className="hover:bg-dark-800">
                    <td className="font-medium text-dark-100">{rule.display_name}</td>
                    <td className="text-dark-400 text-sm">{rule.rule_type.replace(/_/g, ' ')}</td>
                    <td className="text-dark-400 text-sm capitalize">{rule.scope}</td>
                    <td className="font-mono text-dark-100">
                      {rule.threshold_value !== null ? rule.threshold_value + (rule.rule_type.includes('pct') || rule.rule_type.includes('loss') ? '%' : 'x') : '—'}
                    </td>
                    <td className="text-dark-300">{rule.violation_action.replace(/_/g, ' ')}</td>
                    <td>
                      <span className={cn('badge', rule.is_active ? 'badge-success' : 'badge-neutral')}>
                        {rule.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>
                      <span className={cn('badge', rule.is_blocking ? 'badge-danger' : 'badge-warning')}>
                        {rule.is_blocking ? 'Yes' : 'No'}
                      </span>
                    </td>
                    <td className="font-mono text-dark-100">{rule.priority}</td>
                    <td className="font-mono text-dark-100">{rule.trigger_count}</td>
                    <td>
                      <button className="btn btn-secondary btn-sm px-2 py-1" title="Edit">
                        <Settings className="w-3 h-3" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Violations Tab */}
      {activeTab === 'violations' && (
        <div className="card overflow-hidden">
          {violations.length === 0 ? (
            <div className="text-center py-12">
              <CheckCircle className="w-12 h-12 text-accent-green mx-auto mb-4" />
              <h3 className="text-lg font-medium text-dark-300 mb-2">No risk violations</h3>
              <p className="text-dark-500">All risk limits are within acceptable ranges</p>
            </div>
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Rule</th>
                    <th>Severity</th>
                    <th>Current</th>
                    <th>Threshold</th>
                    <th>Excess</th>
                    <th>Action</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {violations.map((v) => (
                    <tr key={v.id} className="hover:bg-dark-800">
                      <td className="text-xs text-dark-400 font-mono">
                        {new Date(v.created_at).toLocaleString()}
                      </td>
                      <td className="font-medium text-dark-100">{v.rule_name}</td>
                      <td>
                        <span className={cn('badge', 
                          v.severity === 'critical' ? 'badge-danger' :
                          v.severity === 'high' ? 'badge-danger' :
                          v.severity === 'medium' ? 'badge-warning' : 'badge-info'
                        )}>
                          {v.severity.toUpperCase()}
                        </span>
                      </td>
                      <td className="font-mono">{v.current_value.toFixed(2)}</td>
                      <td className="font-mono">{v.threshold_value.toFixed(2)}</td>
                      <td className="font-mono text-accent-red">+{v.excess_pct.toFixed(1)}%</td>
                      <td className="text-dark-300">{v.action_taken.replace(/_/g, ' ')}</td>
                      <td>
                        <span className={cn('badge', v.is_resolved ? 'badge-success' : 'badge-warning')}>
                          {v.is_resolved ? 'Resolved' : 'Active'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Account Risk Tab */}
      {activeTab === 'accounts' && (
        <div className="space-y-6">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {accountRisk.map((account) => (
              <div key={account.account_id} className="card">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="font-semibold text-dark-100">{account.account_name}</h3>
                  <span className={cn('badge', account.drawdown_pct > 5 ? 'badge-danger' : account.drawdown_pct > 2 ? 'badge-warning' : 'badge-success')}>
                    DD: {formatPercent(account.drawdown_pct)}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 mb-4">
                  <div>
                    <p className="text-xs text-dark-400">Balance</p>
                    <p className="font-mono text-dark-100">{formatCurrency(account.balance)}</p>
                  </div>
                  <div>
                    <p className="text-xs text-dark-400">Equity</p>
                    <p className="font-mono text-dark-100">{formatCurrency(account.equity)}</p>
                  </div>
                  <div>
                    <p className="text-xs text-dark-400">Daily P&L</p>
                    <p className={cn('font-mono', account.daily_pnl >= 0 ? 'text-accent-green' : 'text-accent-red')}>
                      {account.daily_pnl >= 0 ? '+' : ''}{formatCurrency(account.daily_pnl)} ({formatPercent(account.daily_pnl_pct)})
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-dark-400">Positions</p>
                    <p className="font-mono text-dark-100">{account.open_positions}</p>
                  </div>
                  <div>
                    <p className="text-xs text-dark-400">Margin Level</p>
                    <p className={cn('font-mono', account.margin_level && account.margin_level < 150 ? 'text-accent-red' : account.margin_level && account.margin_level < 200 ? 'text-accent-yellow' : 'text-accent-green')}>
                      {account.margin_level ? account.margin_level.toFixed(0) + '%' : 'N/A'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-dark-400">Exposure</p>
                    <p className={cn('font-mono', account.exposure_pct > 70 ? 'text-accent-red' : account.exposure_pct > 50 ? 'text-accent-yellow' : 'text-accent-green')}>
                      {account.exposure_pct.toFixed(1)}%
                    </p>
                  </div>
                </div>
                <div className="pt-4 border-t border-dark-700">
                  <div className="h-2 bg-dark-800 rounded-full overflow-hidden">
                    <div
                      className={cn('h-full rounded-full transition-all',
                        account.exposure_pct > 80 ? 'bg-accent-red' :
                        account.exposure_pct > 60 ? 'bg-accent-yellow' : 'bg-accent-green'
                      )}
                      style={{ width: `${Math.min(account.exposure_pct, 100)}%` }}
                    />
                  </div>
                  <p className="text-xs text-dark-500 mt-1">Portfolio Exposure</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Create Rule Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Create Risk Rule</h2>
              <button onClick={() => setShowCreateModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <CreateRiskRuleForm onSubmit={handleCreateRule} onClose={() => setShowCreateModal(false)} />
          </div>
        </div>
      )}
    </div>
  )
}

function CreateRiskRuleForm({ onSubmit, onClose }: { onSubmit: (data: any) => void; onClose: () => void }) {
  const [formData, setFormData] = useState({
    name: '',
    display_name: '',
    rule_type: 'max_daily_loss',
    scope: 'global',
    threshold_value: '',
    violation_action: 'reject_order',
    is_blocking: true,
    priority: 100,
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit({
      ...formData,
      threshold_value: parseFloat(formData.threshold_value),
      priority: parseInt(formData.priority),
    })
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Rule Name (ID)</label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          className="input"
          placeholder="my_custom_rule"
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
          placeholder="My Custom Rule"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Rule Type</label>
        <select
          value={formData.rule_type}
          onChange={(e) => setFormData({ ...formData, rule_type: e.target.value })}
          className="select input"
        >
          <option value="max_daily_loss">Max Daily Loss</option>
          <option value="max_drawdown">Max Drawdown</option>
          <option value="max_risk_per_trade">Max Risk Per Trade</option>
          <option value="max_portfolio_exposure">Max Portfolio Exposure</option>
          <option value="max_leverage">Max Leverage</option>
          <option value="max_consecutive_losses">Max Consecutive Losses</option>
          <option value="max_correlated_positions">Max Correlated Positions</option>
          <option value="max_position_size">Max Position Size</option>
          <option value="max_daily_trades">Max Daily Trades</option>
          <option value="margin_level">Margin Level</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Scope</label>
        <select
          value={formData.scope}
          onChange={(e) => setFormData({ ...formData, scope: e.target.value })}
          className="select input"
        >
          <option value="global">Global</option>
          <option value="account">Account</option>
          <option value="strategy">Strategy</option>
          <option value="agent">Agent</option>
          <option value="instrument">Instrument</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Threshold Value</label>
        <input
          type="number"
          step="0.1"
          value={formData.threshold_value}
          onChange={(e) => setFormData({ ...formData, threshold_value: e.target.value })}
          className="input"
          placeholder="e.g., 2.0"
          required
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Violation Action</label>
        <select
          value={formData.violation_action}
          onChange={(e) => setFormData({ ...formData, violation_action: e.target.value })}
          className="select input"
        >
          <option value="log">Log Only</option>
          <option value="warn">Warn</option>
          <option value="reject_order">Reject Order</option>
          <option value="reduce_position">Reduce Position</option>
          <option value="close_position">Close Position</option>
          <option value="close_all_positions">Close All Positions</option>
          <option value="halt_strategy">Halt Strategy</option>
          <option value="halt_agent">Halt Agent</option>
          <option value="halt_account">Halt Account</option>
          <option value="kill_switch">Kill Switch</option>
        </select>
      </div>
      <div className="flex items-center gap-2">
        <input
          type="checkbox"
          id="is_blocking"
          checked={formData.is_blocking}
          onChange={(e) => setFormData({ ...formData, is_blocking: e.target.checked })}
          className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
        />
        <label htmlFor="is_blocking" className="text-sm text-dark-300">Blocking (reject orders)</label>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Priority</label>
        <input
          type="number"
          value={formData.priority}
          onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
          className="input"
          min="1"
        />
      </div>
      <div className="flex gap-3 pt-4 border-t border-dark-700">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">Cancel</button>
        <button type="submit" className="btn btn-primary flex-1">Create Rule</button>
      </div>
    </form>
  )
}