import React, { useState } from 'react'
import { cn, formatCurrency, formatPercent, formatNumber } from '../lib/utils'
import { addNotification } from '../store/useStore'
import {
  FileText,
  Download,
  BarChart2,
  PieChart,
  TrendingUp,
  Calendar,
  Clock,
  Plus,
  Eye,
  Settings,
  ChevronDown,
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LineChart, Line } from 'recharts'

interface Report {
  id: number
  name: string
  type: string
  period: string
  status: string
  created_at: string
  generated_at: string | null
}

export function ReportsPage() {
  const [reports, setReports] = useState<Report[]>([
    { id: 1, name: 'Monthly Performance - Dec 2024', type: 'performance', period: 'monthly', status: 'completed', created_at: '2024-12-01', generated_at: '2024-12-01T00:05:00Z' },
    { id: 2, name: 'Risk Analysis - Q4 2024', type: 'risk', period: 'quarterly', status: 'completed', created_at: '2024-10-01', generated_at: '2024-10-01T00:10:00Z' },
    { id: 3, name: 'Strategy Comparison - Trend vs Mean Reversion', type: 'comparison', period: 'custom', status: 'completed', created_at: '2024-11-15', generated_at: '2024-11-15T00:30:00Z' },
    { id: 4, name: 'Daily P&L Report', type: 'pnl', period: 'daily', status: 'pending', created_at: new Date().toISOString().split('T')[0], generated_at: null },
    { id: 5, name: 'Agent Performance Summary', type: 'agent', period: 'weekly', status: 'completed', created_at: '2024-11-25', generated_at: '2024-11-25T00:15:00Z' },
  ])
  const [activeTab, setActiveTab] = useState<'reports' | 'builder'>('reports')
  const [showBuilder, setShowBuilder] = useState(false)

  const reportTypes = [
    { id: 'performance', label: 'Performance Report', icon: TrendingUp, description: 'Comprehensive performance metrics and analytics' },
    { id: 'risk', label: 'Risk Analysis', icon: Shield, description: 'Risk metrics, drawdown analysis, and exposure' },
    { id: 'comparison', label: 'Strategy Comparison', icon: BarChart2, description: 'Compare multiple strategies side by side' },
    { id: 'pnl', label: 'P&L Report', icon: DollarSign, description: 'Detailed profit and loss breakdown' },
    { id: 'agent', label: 'Agent Performance', icon: Bot, description: 'Individual agent performance metrics' },
    { id: 'trade', label: 'Trade Analysis', icon: History, description: 'Trade-by-trade analysis and statistics' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-dark-100">Reports</h1>
          <p className="text-dark-400 text-sm">Generate and view trading reports</p>
        </div>
        <div className="flex items-center gap-3">
          <button className="btn btn-primary" onClick={() => setShowBuilder(true)}>
            <Plus className="w-4 h-4 mr-2" /> Generate Report
          </button>
        </div>
      </div>

      {activeTab === 'builder' && (
        <div className="card">
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-xl font-bold text-dark-100">Report Builder</h2>
            <button onClick={() => setActiveTab('reports')} className="btn btn-secondary">
              Back to Reports
            </button>
          </div>
          <ReportBuilder onClose={() => setActiveTab('reports')} />
        </div>
      )}

      {activeTab === 'reports' && (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 mb-6">
            {reportTypes.map((type) => (
              <div
                key={type.id}
                className="card p-6 cursor-pointer hover:bg-dark-800 transition-colors"
                onClick={() => setShowBuilder(true)} // Would open builder with this type
              >
                <div className="flex items-center justify-between mb-4">
                  <div className="p-3 rounded-xl bg-accent-cyan/10">
                    <type.icon className="w-6 h-6 text-accent-cyan" />
                  </div>
                  <span className="badge badge-info">{type.label}</span>
                </div>
                <h3 className="font-semibold text-dark-100 mb-2">{type.label}</h3>
                <p className="text-sm text-dark-400">{type.description}</p>
              </div>
            ))}
          </div>

          <div className="card overflow-hidden">
            <div className="card-header flex flex-wrap items-center justify-between gap-4">
              <h2 className="card-title">Generated Reports</h2>
              <div className="flex items-center gap-3">
                <div className="relative">
                  <Calendar className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-dark-500" />
                  <input type="date" className="input pl-10 bg-dark-800 w-40" />
                </div>
              </div>
            </div>
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Type</th>
                    <th>Period</th>
                    <th>Status</th>
                    <th>Created</th>
                    <th>Generated</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {reports.map((report) => (
                    <tr key={report.id} className="hover:bg-dark-800">
                      <td className="font-medium text-dark-100">{report.name}</td>
                      <td className="text-dark-300 capitalize">{report.type}</td>
                      <td className="text-dark-300">{report.period}</td>
                      <td>
                        <span className={cn('badge',
                          report.status === 'completed' ? 'badge-success' :
                          report.status === 'pending' ? 'badge-warning' :
                          report.status === 'failed' ? 'badge-danger' : 'badge-neutral'
                        )}>
                          {report.status.toUpperCase()}
                        </span>
                      </td>
                      <td className="text-dark-400 text-sm">{new Date(report.created_at).toLocaleDateString()}</td>
                      <td className="text-dark-400 text-sm">
                        {report.generated_at ? new Date(report.generated_at).toLocaleString() : '—'}
                      </td>
                      <td>
                        <div className="flex items-center gap-1">
                          {report.status === 'completed' && (
                            <button className="btn btn-secondary btn-sm px-2 py-1" title="View">
                              <Eye className="w-3 h-3" />
                            </button>
                          )}
                          <button className="btn btn-secondary btn-sm px-2 py-1" title="Download">
                            <Download className="w-3 h-3" />
                          </button>
                          <button className="btn btn-danger btn-sm px-2 py-1" title="Delete">
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Report Builder Modal */}
      {showBuilder && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-900 border border-dark-700 rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
            <div className="p-6 border-b border-dark-700 flex items-center justify-between">
              <h2 className="text-xl font-bold text-dark-100">Generate Report</h2>
              <button onClick={() => setShowBuilder(false)} className="text-dark-400 hover:text-dark-100">
                <ChevronDown className="w-6 h-6" />
              </button>
            </div>
            <ReportBuilderForm onClose={() => setShowBuilder(false)} />
          </div>
        </div>
      )}
    </div>
  )
}

function ReportBuilder({ onClose }: { onClose: () => void }) {
  // This would be the full report builder form
  return (
    <div className="p-6 space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { id: 'performance', label: 'Performance', icon: TrendingUp },
          { id: 'risk', label: 'Risk Analysis', icon: Shield },
          { id: 'comparison', label: 'Strategy Comparison', icon: BarChart2 },
          { id: 'pnl', label: 'P&L Report', icon: DollarSign },
        ].map((type) => (
          <button
            key={type.id}
            className="card p-4 text-center hover:bg-dark-800 transition-colors"
            onClick={() => alert(`Generating ${type.label} report...`)}
          >
            <div className="p-3 rounded-xl bg-accent-cyan/10 mx-auto mb-3 w-12 h-12 flex items-center justify-center">
              <type.icon className="w-6 h-6 text-accent-cyan" />
            </div>
            <p className="font-medium text-dark-100">{type.label}</p>
          </button>
        ))}
      </div>
      <div className="pt-4 border-t border-dark-700 flex gap-3 justify-end">
        <button onClick={onClose} className="btn btn-secondary">Cancel</button>
      </div>
    </div>
  )
}

function ReportBuilderForm({ onClose }: { onClose: () => void }) {
  const [formData, setFormData] = useState({
    name: '',
    type: 'performance',
    period: 'monthly',
    start_date: new Date(Date.now() - 30 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
    strategies: [] as number[],
    accounts: [] as number[],
    include_charts: true,
    include_trades: true,
    format: 'pdf',
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    alert('Report generation started!')
    onClose()
  }

  return (
    <form onSubmit={handleSubmit} className="p-6 space-y-4">
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Report Name</label>
        <input
          type="text"
          value={formData.name}
          onChange={(e) => setFormData({ ...formData, name: e.target.value })}
          className="input"
          placeholder="My Performance Report"
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Report Type</label>
          <select
            value={formData.type}
            onChange={(e) => setFormData({ ...formData, type: e.target.value })}
            className="select input"
          >
            <option value="performance">Performance</option>
            <option value="risk">Risk Analysis</option>
            <option value="comparison">Strategy Comparison</option>
            <option value="pnl">P&L Report</option>
            <option value="agent">Agent Performance</option>
            <option value="trade">Trade Analysis</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Period</label>
          <select
            value={formData.period}
            onChange={(e) => setFormData({ ...formData, period: e.target.value })}
            className="select input"
          >
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="yearly">Yearly</option>
            <option value="custom">Custom</option>
          </select>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">Start Date</label>
          <input
            type="date"
            value={formData.start_date}
            onChange={(e) => setFormData({ ...formData, start_date: e.target.value })}
            className="input"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-dark-300 mb-1">End Date</label>
          <input
            type="date"
            value={formData.end_date}
            onChange={(e) => setFormData({ ...formData, end_date: e.target.value })}
            className="input"
          />
        </div>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Strategies (optional)</label>
        <select
          multiple
          className="input bg-dark-800 min-h-[100px]"
          placeholder="Select strategies..."
        >
          <option value="1">Trend Following</option>
          <option value="2">Mean Reversion</option>
          <option value="3">Breakout</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Accounts (optional)</label>
        <select
          multiple
          className="input bg-dark-800 min-h-[100px]"
          placeholder="Select accounts..."
        >
          <option value="1">Main Paper Account</option>
          <option value="2">Test Account</option>
        </select>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={formData.include_charts}
            onChange={(e) => setFormData({ ...formData, include_charts: e.target.checked })}
            className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
          />
          <span className="text-sm text-dark-300">Include Charts</span>
        </label>
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={formData.include_trades}
            onChange={(e) => setFormData({ ...formData, include_trades: e.target.checked })}
            className="rounded border-dark-600 text-accent-cyan focus:ring-accent-cyan"
          />
          <span className="text-sm text-dark-300">Include Trade Details</span>
        </label>
      </div>
      <div>
        <label className="block text-sm font-medium text-dark-300 mb-1">Output Format</label>
        <select
          value={formData.format}
          onChange={(e) => setFormData({ ...formData, format: e.target.value })}
          className="select input"
        >
          <option value="pdf">PDF</option>
          <option value="html">HTML</option>
          <option value="csv">CSV (Data Only)</option>
          <option value="json">JSON</option>
        </select>
      </div>
      <div className="flex gap-3 pt-4 border-t border-dark-700">
        <button type="button" onClick={onClose} className="btn btn-secondary flex-1">Cancel</button>
        <button type="submit" className="btn btn-primary flex-1">Generate Report</button>
      </div>
    </form>
  )
}