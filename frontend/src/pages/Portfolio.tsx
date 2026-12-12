import React, { useEffect, useState } from 'react'
import { cn, formatCurrency, formatNumber, formatPercent, getPnlColor } from '../lib/utils'
import {
  Briefcase,
  TrendingUp,
  TrendingDown,
  DollarSign,
  PieChart,
  BarChart2,
  Globe,
  Layers,
  RefreshCw,
} from 'lucide-react'
import { PieChart as RechartsPieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts'

export function PortfolioPage() {
  const [portfolioData, setPortfolioData] = useState({
    totalValue: 125430.50,
    totalPnl: 25430.50,
    totalReturn: 25.43,
    cash: 45230.50,
    invested: 80200.00,
    positions: [
      { symbol: 'EURUSD', value: 15230.50, pnl: 1230.50, pnlPct: 8.78, allocation: 18.9 },
      { symbol: 'XAUUSD', value: 25000.00, pnl: 3500.00, pnlPct: 16.28, allocation: 31.2 },
      { symbol: 'US500', value: 18500.00, pnl: -500.00, pnlPct: -2.63, allocation: 23.1 },
      { symbol: 'BTCUSDT', value: 12469.50, pnl: 2469.50, pnlPct: 24.69, allocation: 15.5 },
      { symbol: 'AAPL', value: 9000.00, pnl: 1200.00, pnlPct: 15.38, allocation: 11.3 },
    ],
    byAssetClass: [
      { name: 'Forex', value: 40230.50, color: '#00ffc8' },
      { name: 'Metals', value: 25000.00, color: '#ffcc00' },
      { name: 'Indices', value: 18500.00, color: '#ff8800' },
      { name: 'Crypto', value: 12469.50, color: '#ff3366' },
      { name: 'Stocks', value: 9000.00, color: '#00ff88' },
    ],
    byCurrency: [
      { name: 'USD', value: 98230.50, color: '#00ffc8' },
      { name: 'EUR', value: 27200.00, color: '#ffcc00' },
    ],
    monthlyReturns: [
      { month: 'Jan', return: 3.2 },
      { month: 'Feb', return: -1.5 },
      { month: 'Mar', return: 5.8 },
      { month: 'Apr', return: 2.1 },
      { month: 'May', return: 4.3 },
      { month: 'Jun', return: -0.8 },
      { month: 'Jul', return: 3.9 },
      { month: 'Aug', return: 2.7 },
      { month: 'Sep', return: 1.9 },
      { month: 'Oct', return: 4.1 },
      { month: 'Nov', return: -1.2 },
      { month: 'Dec', return: 3.5 },
    ],
  })
  const [loading] = useState(false)

  const COLORS = ['#00ffc8', '#ffcc00', '#ff8800', '#ff3366', '#00ff88', '#8888ff', '#ff88ff']

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Portfolio</h1>
          <p className="text-dark-400 text-sm">Portfolio overview and allocation analysis</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-secondary">
            <RefreshCw className="w-4 h-4 mr-2" /> Refresh
          </button>
          <button className="btn btn-primary">
            <PieChart className="w-4 h-4 mr-2" /> Rebalance
          </button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="dashboard-grid">
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Total Value</p>
              <p className="text-2xl md:text-3xl font-bold font-mono text-dark-100 mt-1">
                {formatCurrency(portfolioData.totalValue)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-accent-cyan/10">
              <Briefcase className="w-6 h-6 text-accent-cyan" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Total P&L</p>
              <p className={cn('text-2xl md:text-3xl font-bold font-mono', getPnlColor(portfolioData.totalPnl))}>
                {portfolioData.totalPnl >= 0 ? '+' : ''}{formatCurrency(portfolioData.totalPnl)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-accent-green/10">
              <TrendingUp className="w-6 h-6 text-accent-green" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Total Return</p>
              <p className={cn('text-2xl md:text-3xl font-bold font-mono', getPnlColor(portfolioData.totalReturn))}>
                {portfolioData.totalReturn >= 0 ? '+' : ''}{formatPercent(portfolioData.totalReturn)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-accent-yellow/10">
              <DollarSign className="w-6 h-6 text-accent-yellow" />
            </div>
          </div>
        </div>
        <div className="col-span-12 md:col-span-6 lg:col-span-3 card">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-dark-400 uppercase tracking-wider">Cash / Invested</p>
              <p className="text-2xl md:text-3xl font-bold font-mono text-dark-100 mt-1">
                {formatCurrency(portfolioData.cash)} / {formatCurrency(portfolioData.invested)}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-accent-blue/10">
              <Layers className="w-6 h-6 text-accent-blue" />
            </div>
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="dashboard-grid">
        {/* Allocation by Asset Class */}
        <div className="col-span-12 lg:col-span-6 card">
          <div className="card-header">
            <h2 className="card-title">Allocation by Asset Class</h2>
            <PieChart className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="h-72 flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <RechartsPieChart>
                <Pie
                  data={portfolioData.byAssetClass}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  fill="#8884d8"
                  paddingAngle={2}
                  dataKey="value"
                  nameKey="name"
                  label={({ name, percent }) => `${name} ${(percent * 100).toFixed(1)}%`}
                  labelLine={false}
                >
                  {portfolioData.byAssetClass.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value: number) => [formatCurrency(value), 'Value']}
                  contentStyle={{
                    backgroundColor: '#1e293b',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                  }}
                />
                <Legend
                  layout="vertical"
                  align="right"
                  verticalAlign="middle"
                  iconType="circle"
                  formatter={(name) => portfolioData.byAssetClass.find(e => e.name === name)?.name || name}
                />
              </RechartsPieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Monthly Returns */}
        <div className="col-span-12 lg:col-span-6 card">
          <div className="card-header">
            <h2 className="card-title">Monthly Returns (%)</h2>
            <BarChart2 className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={portfolioData.monthlyReturns}
                margin={{ top: 10, right: 10, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis
                  dataKey="month"
                  tick={{ fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                  axisLine={{ stroke: '#1e293b' }}
                  tickLine={false}
                />
                <YAxis
                  tickFormatter={(value) => `${value}%`}
                  tick={{ fill: '#64748b', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                  axisLine={{ stroke: '#1e293b' }}
                  tickLine={false}
                />
                <Tooltip
                  formatter={(value: number) => [`${value.toFixed(2)}%`, 'Return']}
                  contentStyle={{
                    backgroundColor: '#1e293b',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                  }}
                />
                <Bar
                  dataKey="return"
                  fill="#00ffc8"
                  radius={[4, 4, 0, 0]}
                  maxBarWidth={40}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Positions Table */}
        <div className="col-span-12 lg:col-span-6 card">
          <div className="card-header">
            <h2 className="card-title">Positions</h2>
            <Globe className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Value</th>
                  <th>P&L</th>
                  <th>P&L %</th>
                  <th>Allocation</th>
                </tr>
              </thead>
              <tbody>
                {portfolioData.positions.map((pos, i) => (
                  <tr key={i} className="hover:bg-dark-800">
                    <td className="font-mono font-medium text-dark-100">{pos.symbol}</td>
                    <td className="font-mono text-dark-100">{formatCurrency(pos.value)}</td>
                    <td className={cn('font-mono font-medium', getPnlColor(pos.pnl))}>
                      {pos.pnl >= 0 ? '+' : ''}{formatCurrency(pos.pnl)}
                    </td>
                    <td className={cn('font-mono font-medium', getPnlColor(pos.pnlPct))}>
                      {pos.pnlPct >= 0 ? '+' : ''}{formatPercent(pos.pnlPct)}
                    </td>
                    <td>
                      <div className="w-32 h-2 bg-dark-800 rounded-full overflow-hidden">
                        <div
                          className="h-full bg-accent-cyan rounded-full transition-all"
                          style={{ width: `${pos.allocation}%` }}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Allocation by Currency */}
        <div className="col-span-12 lg:col-span-6 card">
          <div className="card-header">
            <h2 className="card-title">Allocation by Currency</h2>
            <Layers className="w-5 h-5 text-accent-cyan" />
          </div>
          <div className="h-72 flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <RechartsPieChart>
                <Pie
                  data={portfolioData.byCurrency}
                  cx="50%"
                  cy="50%"
                  innerRadius={60}
                  outerRadius={100}
                  fill="#8884d8"
                  paddingAngle={2}
                  dataKey="value"
                  nameKey="name"
                  label={({ name, percent }) => `${name} ${(percent * 100).toFixed(1)}%`}
                  labelLine={false}
                >
                  {portfolioData.byCurrency.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value: number) => [formatCurrency(value), 'Value']}
                  contentStyle={{
                    backgroundColor: '#1e293b',
                    border: '1px solid #334155',
                    borderRadius: '8px',
                  }}
                />
                <Legend
                  layout="vertical"
                  align="right"
                  verticalAlign="middle"
                  iconType="circle"
                />
              </RechartsPieChart>
            </ResponsiveContainer>
          </div>
        </div>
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

function formatNumber(num: number): string {
  if (num >= 1e6) return (num / 1e6).toFixed(2) + 'M'
  if (num >= 1e3) return (num / 1e3).toFixed(2) + 'K'
  return num.toFixed(2)
}

function getPnlColor(pnl: number): string {
  if (pnl > 0) return 'text-accent-green'
  if (pnl < 0) return 'text-accent-red'
  return 'text-dark-400'
}