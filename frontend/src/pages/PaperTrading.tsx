import React, { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { cn, formatNumber, formatCurrency, formatPercent, getSideColor, getPnlColor, getPnlBgColor } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  CreditCard,
  Plus,
  Search,
  Filter,
  TrendingUp,
  TrendingDown,
  DollarSign,
  Activity,
  Send,
  X,
  ChevronDown,
  MoreVertical,
} from 'lucide-react'

interface Account {
  id: number
  name: string
  status: string
  initial_balance: number
  current_balance: number
  equity: number
  free_margin: number
  used_margin: number
  drawdown: number
  max_drawdown: number
  total_trades: number
  winning_trades: number
  losing_trades: number
}

interface Position {
  symbol: string
  side: string
  quantity: number
  entry_price: number
  current_price: number
  unrealized_pnl: number
  stop_loss: number | null
  take_profit: number | null
}

interface Trade {
  symbol: string
  side: string
  quantity: number
  price: number
  pnl: number
  timestamp: string
}

export function PaperTradingPage() {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [selectedAccount, setSelectedAccount] = useState<Account | null>(null)
  const [positions, setPositions] = useState<Position[]>([])
  const [trades, setTrades] = useState<Trade[]>([])
  const [loading, setLoading] = useState(true)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showOrderModal, setShowOrderModal] = useState(false)
  const [orderForm, setOrderForm] = useState({
    symbol: '',
    side: 'buy',
    order_type: 'market',
    quantity: '',
    price: '',
    stop_price: '',
    stop_loss: '',
    take_profit: '',
  })

  useEffect(() => {
    loadAccounts()
    const interval = setInterval(() => {
      if (selectedAccount) loadAccountSummary(selectedAccount.id)
    }, 5000)
    return () => clearInterval(interval)
  }, [selectedAccount])

  const loadAccounts = async () => {
    try {
      const data = await api.getAccounts()
      setAccounts(data)
      if (data.length > 0 && !selectedAccount) {
        setSelectedAccount(data[0])
        loadAccountSummary(data[0].id)
      }
      setLoading(false)
    } catch (error) {
      console.error('Failed to load accounts:', error)
      setLoading(false)
    }
  }

  const loadAccountSummary = async (accountId: number) => {
    try {
      const summary = await api.getAccount(accountId)
      setSelectedAccount(prev => prev ? { ...prev, ...summary.account } : null)
      setPositions(summary.positions)
      setTrades(summary.recent_trades)
    } catch (error) {
      console.error('Failed to load account summary:', error)
    }
  }

  const handleCreateAccount = async (accountData: any) => {
    try {
      await api.createAccount(accountData)
      addNotification({ type: 'success', message: 'Account created successfully' })
      setShowCreateModal(false)
      loadAccounts()
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to create account' })
    }
  }

  const handlePlaceOrder = async () => {
    if (!selectedAccount) return
    try {
      await api.placeOrder(selectedAccount.id, {
        symbol: orderForm.symbol,
        side: orderForm.side as 'buy' | 'sell',
        order_type: orderForm.order_type as 'market' | 'limit' | 'stop' | 'stop_limit',
        quantity: parseFloat(orderForm.quantity),
        price: orderForm.price ? parseFloat(orderForm.price) : undefined,
        stop_price: orderForm.stop_price ? parseFloat(orderForm.stop_price) : undefined,
        stop_loss: orderForm.stop_loss ? parseFloat(orderForm.stop_loss) : undefined,
        take_profit: orderForm.take_profit ? parseFloat(orderForm.take_profit) : undefined,
      })
      addNotification({ type: 'success', message: 'Order placed successfully' })
      setShowOrderModal(false)
      setOrderForm({ symbol: '', side: 'buy', order_type: 'market', quantity: '', price: '', stop_price: '', stop_loss: '', take_profit: '' })
      loadAccountSummary(selectedAccount.id)
    } catch (error: any) {
      addNotification({ type: 'error', message: error.response?.data?.detail || 'Failed to place order' })
    }
  }

  const handleClosePosition = async (positionId: number) => {
    try {
      await api.closePosition(positionId)
      addNotification({ type: 'success', message: 'Position closed' })
      if (selectedAccount) loadAccountSummary(selectedAccount.id)
    } catch (error) {
      addNotification({ type: 'error', message: 'Failed to close position' })
    }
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
          <h1 className="text-2xl font-bold text-dark-100">Paper Trading</h1>
          <p className="text-dark-400 text-sm">Simulated trading with virtual accounts</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-primary" onClick={() => setShowCreateModal(true)}>
            <Plus className="w-4 h-4 mr-2" /> New Account
          </button>
          {selectedAccount && (
            <button className="btn btn-primary" onClick={() => setShowOrderModal(true)}>
              <Send className="w-4 h-4 mr-2" /> Place Order
            </button>
          )}
        </div>
      </div>

      <div className="dashboard-grid">
        {/* Accounts */}
        <div className="col-span-12 lg:col-span-4 card">
          <div className="card-header">
            <h2 className="card-title">Virtual Accounts</h2>
            <CreditCard className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="space-y-3">
            {accounts.map((account) => (
              <div
                key={account.id}
                className={cn(
                  'p-3 rounded-lg cursor-pointer transition-colors',
                  selectedAccount?.id === account.id
                    ? 'bg-accent-cyan/10 border border-accent-cyan/20'
                    : 'hover:bg-dark-800'
                )}
                onClick={() => { setSelectedAccount(account); loadAccountSummary(account.id) }}
              >
                <div className="flex items-center justify-between mb-2">
                  <h3 className="font-medium text-dark-100">{account.name}</h3>
                  <span className={cn('badge', account.status === 'active' ? 'badge-success' : 'badge-neutral')}>
                    {account.status}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <div>
                    <p className="text-dark-400">Balance</p>
                    <p className="font-mono text-dark-100">{formatCurrency(account.current_balance)}</p>
                  </div>
                  <div>
                    <p className="text-dark-400">Equity</p>
                    <p className="font-mono text-dark-100">{formatCurrency(account.equity)}</p>
                  </div>
                  <div>
                    <p className="text-dark-400">P&L</p>
                    <p className={cn('font-mono', getPnlColor(account.equity - account.initial_balance))}>
                      {formatCurrency(account.equity - account.initial_balance)}
                    </p>
                  </div>
                  <div>
                    <p className="text-dark-400">DD</p>
                    <p className="font-mono text-accent-red">{formatCurrency(account.drawdown)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Selected Account Details */}
        {selectedAccount && (
          <>
            <div className="col-span-12 lg:col-span-8 card">
              <div className="card-header flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h2 className="card-title">{selectedAccount.name}</h2>
                  <p className="text-sm text-dark-400">Account ID: {selectedAccount.id}</p>
                </div>
                <div className="flex items-center gap-4 text-sm">
                  <div className="flex items-center gap-2">
                    <DollarSign className="w-4 h-4 text-dark-400" />
                    <span>Balance: <span className="font-mono text-dark-100">{formatCurrency(selectedAccount.current_balance)}</span></span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Wallet className="w-4 h-4 text-dark-400" />
                    <span>Equity: <span className="font-mono text-dark-100">{formatCurrency(selectedAccount.equity)}</span></span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Activity className="w-4 h-4 text-dark-400" />
                    <span>Free Margin: <span className="font-mono text-dark-100">{formatCurrency(selectedAccount.free_margin)}</span></span>
                  </div>
                  <div className="flex items-center gap-2">
                    <TrendingDown className="w-4 h-4 text-accent-red" />
                    <span className={cn('font-mono', getPnlColor(selectedAccount.equity - selectedAccount.initial_balance))}>
                      P&L: {formatCurrency(selectedAccount.equity - selectedAccount.initial_balance)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Positions */}
              <h3 className="font-semibold text-dark-100 mb-3">Open Positions</h3>
              <div className="table-container">
                <table>
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th>Side</th>
                      <th>Qty</th>
                      <th>Entry</th>
                      <th>Current</th>
                      <th>Unrealized P&L</th>
                      <th>SL / TP</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {positions.map((pos, i) => (
                      <tr key={i}>
                        <td className="font-mono font-medium text-dark-100">{pos.symbol}</td>
                        <td className={cn('font-medium', getSideColor(pos.side))}>{pos.side.toUpperCase()}</td>
                        <td className="font-mono">{formatNumber(pos.quantity)}</td>
                        <td className="font-mono">{formatCurrency(pos.entry_price, 'USD', 5)}</td>
                        <td className="font-mono">{formatCurrency(pos.current_price, 'USD', 5)}</td>
                        <td className={cn('font-mono font-medium', getPnlColor(pos.unrealized_pnl))}>
                          {pos.unrealized_pnl >= 0 ? '+' : ''}{formatCurrency(pos.unrealized_pnl)}
                        </td>
                        <td className="font-mono text-xs text-dark-400">
                          {pos.stop_loss ? `SL: ${formatCurrency(pos.stop_loss, 'USD', 5)}` : '—'}<br/>
                          {pos.take_profit ? `TP: ${formatCurrency(pos.take_profit, 'USD', 5)}` : '—'}
                        </td>
                        <td>
                          <button
                            onClick={() => handleClosePosition(i)} // Would need actual position ID
                            className="btn btn-danger btn-sm px-2 py-1"
                          >
                            <X className="w-3 h-3" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {positions.length === 0 && (
                <div className="text-center py-8 text-dark-500">No open positions</div>
              )}
            </div>

            {/* Recent Trades */}
            <div className="col-span-12 lg:col-span-4 card">
              <div className="card-header">
                <h2 className="card-title">Recent Trades</h2>
                <Activity className="w-5 h-5 text-accent-cyan" />
              </div>
              <div className="table-container max-h-96 overflow-y-auto">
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
                    {trades.slice(0, 20).map((trade, i) => (
                      <tr key={i}>
                        <td className="text-xs text-dark-400 font-mono">{new Date(trade.timestamp).toLocaleTimeString()}</td>
                        <td className="font-mono text-dark-100">{trade.symbol}</td>
                        <td className={cn('font-medium', getSideColor(trade.side))}>{trade.side.toUpperCase()}</td>
                        <td className="font-mono">{formatNumber(trade.quantity)}</td>
                        <td className="font-mono">{formatCurrency(trade.price, 'USD', 5)}</td>
                        <td className={cn('font-mono font-medium', getPnlColor(trade.pnl))}>
                          {trade.pnl >= 0 ? '+' : ''}{formatCurrency(trade.pnl)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {trades.length === 0 && <div className="text-center py-8 text-dark-500">No trades yet</div>}
            </div>
          </>
        )}
      </div>

      {/* Create Account Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Create Virtual Account</h2>
              <button onClick={() => setShowCreateModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <CreateAccountForm onSubmit={handleCreateAccount} onClose={() => setShowCreateModal(false)} />
          </div>
        </div>
      )}

      {/* Place Order Modal */}
      {showOrderModal && selectedAccount && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-md max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Place Order</h2>
              <button onClick={() => setShowOrderModal(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <PlaceOrderForm
              orderForm={orderForm}
              setOrderForm={setOrderForm}
              onSubmit={handlePlaceOrder}
              onClose={() => setShowOrderModal(false)}
            />
          </div>
        </div>
      )}
    </div>
  )
}

function CreateAccountForm({ onSubmit, onClose }: { onSubmit: (data: any) => void; onClose: () => void }) {
  const [formData, setFormData] = useState({
    name: '',
    initial_balance: 100000,
    base_currency: 'USD',
    max_daily_loss: '',
    max_drawdown_pct: '',
    max_positions: 20,
    max_leverage: 10,
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit({
      ...formData,
      initial_balance: parseFloat(formData.initial_balance),
      max_daily_loss: formData.max_daily_loss ? parseFloat(formData.max_daily_loss) : undefined,
      max_drawdown_pct: formData.max_drawdown_pct ? parseFloat(formData.max_drawdown_pct) : undefined,
      max_positions: parseInt(formData.max_positions),
      max_leverage: parseFloat(formData.max_leverage),
    })
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Account Name</label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          className="input"
          placeholder="My Paper Account"
          required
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
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Max Daily Loss</label>
          <input
            type="number"
            step="0.1"
            value={formData.max_daily_loss}
            onChange={(e) => setFormData({ ...formData, max_daily_loss: e.target.value })}
            className="input"
            placeholder="Optional"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Max Drawdown %</label>
          <input
            type="number"
            step="0.1"
            value={formData.max_drawdown_pct}
            onChange={(e) => setFormData({ ...formData, max_drawdown_pct: e.target.value })}
            className="input"
            placeholder="Optional"
          />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Max Positions</label>
          <input
            type="number"
            value={formData.max_positions}
            onChange={(e) => setFormData({ ...formData, max_positions: e.target.value })}
            className="input"
            min="1"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Max Leverage</label>
          <input
            type="number"
            step="0.1"
            value={formData.max_leverage}
            onChange={(e) => setFormData({ ...formData, max_leverage: e.target.value })}
            className="input"
            min="1"
          />
        </div>
      </div>
      <div className="flex gap-3 pt-4 border-t border-dark-700">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">Cancel</button>
        <button type="submit" className="btn btn-primary flex-1">Create Account</button>
      </div>
    </form>
  )
}

function PlaceOrderForm({ orderForm, setOrderForm, onSubmit, onClose }: any) {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    onSubmit()
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Symbol</label>
        <input
          type="text"
          value={orderForm.symbol}
          onChange={(e) => setOrderForm({ ...orderForm, symbol: e.target.value.toUpperCase() })}
          className="input"
          placeholder="EURUSD"
          required
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Side</label>
          <select
            value={orderForm.side}
            onChange={(e) => setOrderForm({ ...orderForm, side: e.target.value })}
            className="select input"
          >
            <option value="buy">Buy</option>
            <option value="sell">Sell</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Order Type</label>
          <select
            value={orderForm.order_type}
            onChange={(e) => setOrderForm({ ...orderForm, order_type: e.target.value })}
            className="select input"
          >
            <option value="market">Market</option>
            <option value="limit">Limit</option>
            <option value="stop">Stop</option>
            <option value="stop_limit">Stop Limit</option>
          </select>
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Quantity</label>
        <input
          type="number"
          step="0.01"
          value={orderForm.quantity}
          onChange={(e) => setOrderForm({ ...orderForm, quantity: e.target.value })}
          className="input"
          placeholder="1.0"
          required
        />
      </div>
      {(orderForm.order_type === 'limit' || orderForm.order_type === 'stop_limit') && (
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Limit Price</label>
          <input
            type="number"
            step="0.00001"
            value={orderForm.price}
            onChange={(e) => setOrderForm({ ...orderForm, price: e.target.value })}
            className="input"
            placeholder="1.08500"
          />
        </div>
      )}
      {(orderForm.order_type === 'stop' || orderForm.order_type === 'stop_limit') && (
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Stop Price</label>
          <input
            type="number"
            step="0.00001"
            value={orderForm.stop_price}
            onChange={(e) => setOrderForm({ ...orderForm, stop_price: e.target.value })}
            className="input"
            placeholder="1.08000"
          />
        </div>
      )}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Stop Loss</label>
          <input
            type="number"
            step="0.00001"
            value={orderForm.stop_loss}
            onChange={(e) => setOrderForm({ ...orderForm, stop_loss: e.target.value })}
            className="input"
            placeholder="Optional"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Take Profit</label>
          <input
            type="number"
            step="0.00001"
            value={orderForm.take_profit}
            onChange={(e) => setOrderForm({ ...orderForm, take_profit: e.target.value })}
            className="input"
            placeholder="Optional"
          />
        </div>
      </div>
      <div className="flex gap-3 pt-4 border-t border-dark-700">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">Cancel</button>
        <button type="submit" className="btn btn-primary flex-1">Place Order</button>
      </div>
    </form>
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

function formatNumber(num: number): string {
  if (num >= 1e6) return (num / 1e6).toFixed(2) + 'M'
  if (num >= 1e3) return (num / 1e3).toFixed(2) + 'K'
  return num.toFixed(2)
}